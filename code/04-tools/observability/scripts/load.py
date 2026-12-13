"""制造流量，并直接向 Prometheus 查询，验证指标是否正确。只用 Python 标准库。

  python scripts/load.py                          # 正常流量 60 秒
  python scripts/load.py --chaos 0.3 800          # 先注入故障：30% 支付失败、额外慢 800 毫秒，再压 60 秒
  python scripts/load.py --seconds 30 --java http://localhost:8080 --python http://localhost:8090 --prom http://localhost:9090
"""

import argparse
import collections
import json
import random
import threading
import time
import urllib.parse
import urllib.request


def post(url: str, body: dict | None = None) -> tuple[int, dict]:
    data = json.dumps(body).encode() if body is not None else b""
    req = urllib.request.Request(url, data=data, method="POST", headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status, json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}")


def prom_query(prom: str, q: str) -> list:
    url = f"{prom}/api/v1/query?" + urllib.parse.urlencode({"query": q})
    with urllib.request.urlopen(url, timeout=10) as r:
        return json.loads(r.read())["data"]["result"]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--java", default="http://localhost:8080")
    ap.add_argument("--python", default="http://localhost:8090")
    ap.add_argument("--prom", default="http://localhost:9090")
    ap.add_argument("--seconds", type=int, default=60)
    ap.add_argument("--chaos", nargs=2, metavar=("ERROR_RATE", "SLOW_MS"))
    args = ap.parse_args()

    error_rate, slow_ms = (float(args.chaos[0]), int(args.chaos[1])) if args.chaos else (0.0, 0)
    for base in (args.java, args.python):
        print(f"设置故障注入 {base}: ", post(f"{base}/admin/chaos?errorRate={error_rate}&slowMs={slow_ms}")[1])

    stats = collections.Counter()
    sample_trace = {}
    lock = threading.Lock()
    stop = time.monotonic() + args.seconds

    def worker(base: str):
        while time.monotonic() < stop:
            # 95% 正常商品，5% 不存在的商品（会返回 404，属于客户端错误，不算进错误率）
            sku = random.choice(["1001", "1002"]) if random.random() > 0.05 else "9999"
            status, body = post(f"{base}/api/orders", {"sku": sku, "qty": random.randint(1, 3), "userId": f"u{random.randint(1, 500)}"})
            with lock:
                stats[(base, status)] += 1
                if status >= 500 and base not in sample_trace:
                    sample_trace[base] = body.get("trace_id")
            time.sleep(0.05)

    threads = [threading.Thread(target=worker, args=(b,), daemon=True) for b in (args.java, args.python) for _ in range(4)]
    print(f"\n压测 {args.seconds} 秒，每个服务 4 个并发 ...")
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    print("\n客户端统计（服务, 状态码）→ 次数")
    for (base, status), n in sorted(stats.items()):
        print(f"  {base:<28} {status}  {n}")
    for base, tid in sample_trace.items():
        print(f"  {base} 的一个失败请求 trace_id = {tid}（拿去 Jaeger 搜索，或在日志里 grep）")

    print("\n等待 Prometheus 再拉一次指标（20 秒）...")
    time.sleep(20)
    queries = {
        "QPS": 'sum by (application) (rate(http_server_requests_seconds_count{uri="/api/orders"}[1m]))',
        "错误率": 'sum by (application) (rate(http_server_requests_seconds_count{uri="/api/orders",outcome="SERVER_ERROR"}[1m]))'
                  ' / sum by (application) (rate(http_server_requests_seconds_count{uri="/api/orders"}[1m]))',
        "P99 秒": 'histogram_quantile(0.99, sum by (application, le) (rate(http_server_requests_seconds_bucket{uri="/api/orders"}[1m])))',
    }
    print("\nPrometheus 查询结果（最近 1 分钟）")
    for name, q in queries.items():
        for item in prom_query(args.prom, q):
            print(f"  {name:<6} {item['metric'].get('application', ''):<14} {float(item['value'][1]):.3f}")

    firing = prom_query(args.prom, 'ALERTS')
    print("\n当前告警（pending 表示条件成立但还没持续够 for 的时间，firing 表示已经触发）")
    if not firing:
        print("  无")
    for a in firing:
        m = a["metric"]
        print(f"  {m.get('alertname')}  {m.get('application', m.get('job', ''))}  {m.get('alertstate')}")


if __name__ == "__main__":
    main()
