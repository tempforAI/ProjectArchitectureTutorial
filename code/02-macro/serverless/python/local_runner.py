"""
本地「函数平台」模拟器：在你的电脑上演示 Serverless 平台替你做的那些事。

它模拟了：
  - 实例池：每个函数有若干个实例，一个实例同一时刻只处理一个请求
  - 冷启动：没有空闲实例时，新开一个实例，要先执行模块顶层的初始化代码（真的重新加载一遍模块）
  - 热启动：有空闲实例就直接复用，模块级变量还在
  - 空闲回收：实例太久没用就被平台回收（这里用虚拟时钟快进，不用真等）
  - 三种触发器：HTTP（API 网关）、队列（SQS 批量 + 部分失败重试）、定时（EventBridge）
  - 计费：按「内存 GB × 执行秒数」和请求次数算钱

用法：
  python local_runner.py demo                    # 跑一遍完整演示
  python local_runner.py serve --port 8080       # 起一个 HTTP 触发器：POST /orders、POST /report
  python local_runner.py bill --requests 10000000 --avg-ms 120 --memory 512   # 算一个月的账

价格只是示意（参考 AWS Lambda 公开价格的量级），真实价格以云厂商官网为准。
"""
import argparse
import importlib.util
import json
import math
import os
import sys
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from types import ModuleType, SimpleNamespace

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)  # 让函数能 import cloud

import cloud  # noqa: E402

# 函数清单：名字 → (代码文件, 内存 MB, 超时秒数)。相当于 serverless.yml / template.yaml 里的配置
FUNCTIONS = {
    "createOrder": ("functions/create_order.py", 512, 10),
    "sendOrderSms": ("functions/send_order_sms.py", 128, 30),
    "dailyReport": ("functions/daily_report.py", 256, 60),
}

# 示意价格（美元）：每百万次请求 0.20，每 GB·秒 0.0000166667；每月免费 100 万次请求和 40 万 GB·秒
PRICE_PER_MILLION_REQUESTS = 0.20
PRICE_PER_GB_SECOND = 0.0000166667
FREE_REQUESTS = 1_000_000
FREE_GB_SECONDS = 400_000
# 对比：一台 2 核 4G 的云服务器每月约 35 美元，为了高可用至少要两台
SERVER_MONTHLY = 35.0
SERVER_COUNT = 2


@dataclass
class Instance:
    """一个函数实例：可以理解成平台替你开的一个小容器"""
    no: int
    module: ModuleType
    init_ms: int
    last_used: float
    busy: bool = True
    served: int = 0


@dataclass
class Stats:
    invocations: int = 0
    cold_starts: int = 0
    gb_seconds: float = 0.0
    by_function: dict = field(default_factory=dict)


class Runtime:
    def __init__(self, idle_timeout_s: int = 900, quiet: bool = False):
        self.idle_timeout_s = idle_timeout_s     # 实例空闲多久被回收（各平台不公开确切值，常见是几分钟到十几分钟）
        self.quiet = quiet
        self.pools: dict[str, list[Instance]] = {name: [] for name in FUNCTIONS}
        self.counter = 0
        self.virtual_offset = 0.0                # 虚拟时钟：快进用
        self.lock = threading.Lock()
        self.stats = Stats()

    def now(self) -> float:
        return time.monotonic() + self.virtual_offset

    def fast_forward(self, seconds: float) -> None:
        """快进时间：模拟「很久没人访问」"""
        self.virtual_offset += seconds

    def _reclaim(self, name: str) -> None:
        """回收空闲太久的实例"""
        pool = self.pools[name]
        alive = [i for i in pool if i.busy or self.now() - i.last_used < self.idle_timeout_s]
        for i in pool:
            if i not in alive and not self.quiet:
                print(f"    （平台回收了 {name} 的实例 #{i.no}：空闲超过 {self.idle_timeout_s // 60} 分钟）")
        self.pools[name] = alive

    def _load_module(self, name: str) -> ModuleType:
        """冷启动的本质：新开一个实例，把函数代码重新加载一遍，模块顶层的初始化代码会再执行一次"""
        path = os.path.join(HERE, FUNCTIONS[name][0])
        spec = importlib.util.spec_from_file_location(f"{name}_{uuid.uuid4().hex[:6]}", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    def invoke(self, name: str, event: dict) -> tuple[object, dict]:
        _, memory_mb, timeout_s = FUNCTIONS[name]
        with self.lock:
            self._reclaim(name)
            inst = next((i for i in self.pools[name] if not i.busy), None)
            if inst is not None:
                inst.busy = True
            else:
                self.counter += 1
                no = self.counter
        cold = inst is None
        if cold:
            t0 = time.perf_counter()
            module = self._load_module(name)
            init_ms = round((time.perf_counter() - t0) * 1000)
            inst = Instance(no=no, module=module, init_ms=init_ms, last_used=self.now())
            with self.lock:
                self.pools[name].append(inst)

        context = SimpleNamespace(function_name=name, memory_limit_in_mb=memory_mb,
                                  aws_request_id=str(uuid.uuid4()),
                                  get_remaining_time_in_millis=lambda: timeout_s * 1000)
        t0 = time.perf_counter()
        try:
            result = inst.module.handler(event, context)
        finally:
            duration_ms = (time.perf_counter() - t0) * 1000
            with self.lock:
                inst.busy = False
                inst.served += 1
                inst.last_used = self.now()

        # 计费：按毫秒向上取整；费用 = 内存(GB) × 计费时长(秒)
        billed_ms = math.ceil(duration_ms)
        gb_s = memory_mb / 1024 * billed_ms / 1000
        with self.lock:
            self.stats.invocations += 1
            self.stats.cold_starts += int(cold)
            self.stats.gb_seconds += gb_s
            f = self.stats.by_function.setdefault(name, {"invocations": 0, "coldStarts": 0})
            f["invocations"] += 1
            f["coldStarts"] += int(cold)
        report = {"function": name, "instance": inst.no, "cold": cold, "initMs": inst.init_ms if cold else 0,
                  "durationMs": round(duration_ms, 1), "billedMs": billed_ms, "memoryMb": memory_mb}
        if not self.quiet:
            kind = f"冷启动 Init {inst.init_ms} ms" if cold else "热启动"
            print(f"  REPORT {name:<12} 实例#{inst.no:<2} {kind:<18} Duration {duration_ms:6.1f} ms  "
                  f"Billed {billed_ms} ms  Memory {memory_mb} MB")
        return result, report

    # ------------------------------------------------------------------ 三种触发器

    def http(self, method: str, path: str, body: dict | None) -> tuple[dict, dict]:
        """HTTP 触发器：把 HTTP 请求包装成 API 网关的事件格式（这里是 2.0 版的简化形态）"""
        event = {"version": "2.0", "routeKey": f"{method} {path}", "rawPath": path,
                 "headers": {"content-type": "application/json"},
                 "requestContext": {"http": {"method": method, "path": path}},
                 "body": json.dumps(body, ensure_ascii=False) if body is not None else None,
                 "isBase64Encoded": False}
        return self.invoke("createOrder", event)

    def drain_queue(self, queue: str = "order-sms", function: str = "sendOrderSms", max_rounds: int = 3) -> None:
        """队列触发器：一批最多 10 条交给函数；函数报告失败的那几条放回队列，下一轮重试"""
        for round_no in range(1, max_rounds + 1):
            batch = cloud.queue_take(queue, 10)
            if not batch:
                return
            result, _ = self.invoke(function, {"Records": batch})
            failed_ids = {f["itemIdentifier"] for f in result.get("batchItemFailures", [])}
            failed = [r for r in batch if r["messageId"] in failed_ids]
            if failed:
                if round_no < max_rounds:
                    print(f"    （第 {round_no} 轮：{len(batch)} 条里 {len(failed)} 条失败，只把这 {len(failed)} 条放回队列重试）")
                    cloud.queue_put_back(queue, failed)
                else:
                    print(f"    （重试 {max_rounds} 轮还失败，{len(failed)} 条消息进入死信队列，等人工处理）")

    def schedule(self, function: str = "dailyReport") -> object:
        """定时触发器：到点了，平台发一个 Scheduled Event 给函数"""
        event = {"source": "aws.events", "detail-type": "Scheduled Event",
                 "time": datetime.now(timezone.utc).replace(microsecond=0).isoformat(), "detail": {}}
        result, _ = self.invoke(function, event)
        return result


# ---------------------------------------------------------------------- 账单

def monthly_bill(requests: int, avg_ms: float, memory_mb: int) -> dict:
    gb_s = requests * memory_mb / 1024 * math.ceil(avg_ms) / 1000
    request_cost = max(0, requests - FREE_REQUESTS) / 1_000_000 * PRICE_PER_MILLION_REQUESTS
    compute_cost = max(0.0, gb_s - FREE_GB_SECONDS) * PRICE_PER_GB_SECOND
    return {"requests": requests, "gbSeconds": round(gb_s), "functionCost": round(request_cost + compute_cost, 2),
            "serverCost": SERVER_MONTHLY * SERVER_COUNT}


def print_bill(requests: int, avg_ms: float, memory_mb: int) -> None:
    b = monthly_bill(requests, avg_ms, memory_mb)
    winner = "函数更省" if b["functionCost"] < b["serverCost"] else "服务器更省"
    print(f"  每月 {requests:>13,} 次 × {avg_ms:g} ms × {memory_mb} MB：函数约 ${b['functionCost']:>9,.2f}，"
          f"{SERVER_COUNT} 台常驻服务器约 ${b['serverCost']:,.2f}  → {winner}")


# ---------------------------------------------------------------------- 演示

def demo() -> None:
    cloud.reset()
    rt = Runtime(idle_timeout_s=900)

    def order(pid: int, qty: int, phone: str) -> dict:
        resp, report = rt.http("POST", "/orders", {"productId": pid, "quantity": qty, "phone": phone})
        return {**json.loads(resp["body"]), "instanceNo": report["instance"]}

    print("\n=== 1. 第一个请求：冷启动 ===")
    o = order(1, 1, "13800000001")
    print(f"  订单 {o['orderId']}，落在实例#{o['instanceNo']}，是这个实例处理的第 {o['invocationsInThisInstance']} 个请求")

    print("\n=== 2. 接着来 4 个请求：热启动，复用同一个实例，模块级变量还在 ===")
    for i in range(4):
        o = order(2, 1, f"1380000000{i + 2}")
    print(f"  最后一个订单落在实例#{o['instanceNo']}，这个实例已经处理了 {o['invocationsInThisInstance']} 个请求")

    print("\n=== 3. 突然来了 6 个并发请求：一个实例忙不过来，平台自动扩容（新实例都要冷启动）===")
    with ThreadPoolExecutor(6) as pool:
        results = list(pool.map(lambda i: order(3, 1, f"1390000000{i}"), range(6)))
    print(f"  6 个请求分布在实例 {sorted({r['instanceNo'] for r in results})}，当前一共 {len(rt.pools['createOrder'])} 个实例")

    print("\n=== 4. 快进 20 分钟，没有任何请求：实例被回收，缩容到 0 ===")
    rt.fast_forward(20 * 60)
    o = order(1, 2, "abc")   # 故意填一个错误的手机号，第 5 步会用到
    print(f"  订单 {o['orderId']}：又是冷启动，新实例#{o['instanceNo']} 的计数从头开始：第 {o['invocationsInThisInstance']} 个请求")

    print(f"\n=== 5. 队列触发：{cloud.queue_size('order-sms')} 条短信消息，每批最多 10 条交给函数，其中 1 条手机号不对 ===")
    rt.drain_queue()

    print("\n=== 6. 定时触发：每天 0 点的销售日报 ===")
    rt.schedule()

    print("\n=== 7. 账单 ===")
    s = rt.stats
    print(f"  本次演示：调用 {s.invocations} 次，冷启动 {s.cold_starts} 次，共 {s.gb_seconds:.3f} GB·秒，"
          f"按示意价格约 ${s.gb_seconds * PRICE_PER_GB_SECOND + s.invocations * PRICE_PER_MILLION_REQUESTS / 1e6:.6f}")
    for name, f in s.by_function.items():
        print(f"    {name:<12} 调用 {f['invocations']:>2} 次，其中冷启动 {f['coldStarts']} 次")
    print("  换算成一个月（每次 120 ms、512 MB，价格为示意，以官网为准）：")
    for n in (100_000, 10_000_000, 100_000_000, 300_000_000):
        print_bill(n, 120, 512)


# ---------------------------------------------------------------------- HTTP 触发器

def serve(port: int) -> None:
    rt = Runtime(idle_timeout_s=900)

    class Handler(BaseHTTPRequestHandler):
        def _send(self, status: int, body: str, cold: bool | None = None) -> None:
            data = body.encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            if cold is not None:
                self.send_header("X-Cold-Start", str(cold).lower())
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_POST(self):
            raw = self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}"
            if self.path == "/orders":
                resp, report = rt.http("POST", "/orders", json.loads(raw))
                self._send(resp["statusCode"], resp["body"], report["cold"])
                # 队列里的短信消息，交给后台线程去触发 sendOrderSms，HTTP 响应不用等它
                threading.Thread(target=rt.drain_queue, daemon=True).start()
            elif self.path == "/report":
                self._send(200, json.dumps(rt.schedule(), ensure_ascii=False))
            elif self.path == "/admin/fast-forward":
                minutes = json.loads(raw).get("minutes", 20)
                rt.fast_forward(minutes * 60)
                self._send(200, json.dumps({"fastForwardedMinutes": minutes}))
            else:
                self._send(404, json.dumps({"detail": "not found"}))

        def do_GET(self):
            if self.path == "/stats":
                s = rt.stats
                self._send(200, json.dumps({"invocations": s.invocations, "coldStarts": s.cold_starts,
                                            "gbSeconds": round(s.gb_seconds, 4), "byFunction": s.by_function,
                                            "instances": {k: len(v) for k, v in rt.pools.items()}}))
            else:
                self._send(404, json.dumps({"detail": "not found"}))

        def log_message(self, *args):
            pass

    print(f"本地函数平台已启动：http://localhost:{port}  （POST /orders、POST /report、GET /stats、POST /admin/fast-forward）")
    ThreadingHTTPServer(("0.0.0.0", port), Handler).serve_forever()


def main() -> None:
    p = argparse.ArgumentParser(description="本地函数平台模拟器")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("demo")
    sp = sub.add_parser("serve")
    sp.add_argument("--port", type=int, default=8080)
    bp = sub.add_parser("bill")
    bp.add_argument("--requests", type=int, required=True, help="每月请求次数")
    bp.add_argument("--avg-ms", type=float, default=100, help="平均每次执行毫秒数")
    bp.add_argument("--memory", type=int, default=512, help="内存 MB")
    args = p.parse_args()
    if args.cmd == "demo":
        demo()
    elif args.cmd == "serve":
        serve(args.port)
    else:
        print_bill(args.requests, args.avg_ms, args.memory)


if __name__ == "__main__":
    main()
