"""演示脚本：只用 Python 标准库，不用装任何东西。

  python scripts/demo.py http://localhost:8000/java            # 看看请求分到了哪些副本
  python scripts/demo.py http://localhost:8000/python
  python scripts/demo.py http://java.shop.local --load 120     # 持续压 120 秒，配合 kubectl get hpa -w 看自动扩容
"""

import collections
import json
import sys
import threading
import time
import urllib.request


def get(url: str, timeout: float = 5) -> tuple[int, dict]:
    try:
        with urllib.request.urlopen(url, timeout=timeout) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}")


def show_spread(base: str, n: int = 12) -> None:
    print(f"\n[1] 这个容器拿到的配置：GET {base}/api/info")
    status, body = get(f"{base}/api/info")
    print(f"    {status} {json.dumps(body, ensure_ascii=False)}")

    print(f"\n[2] 连续请求 {n} 次商品详情，看看落在哪些副本上")
    counter = collections.Counter()
    for _ in range(n):
        _, body = get(f"{base}/api/products/1001")
        counter[body.get("served_by")] += 1
    for host, cnt in counter.most_common():
        print(f"    {host:<40} {cnt} 次")
    print(f"    共 {len(counter)} 个副本在接客")


def load(base: str, seconds: int, workers: int = 8) -> None:
    """多个线程不停地请求烧 CPU 的接口，让 HPA 看到 CPU 升高。"""
    print(f"\n[3] 用 {workers} 个线程压 {seconds} 秒：GET {base}/api/work?ms=200")
    print("    另开一个终端执行：kubectl -n shop get hpa -w   观察副本数变化")
    stop = time.monotonic() + seconds
    lock = threading.Lock()
    stats = collections.Counter()
    hosts: set[str] = set()

    def worker():
        while time.monotonic() < stop:
            try:
                status, body = get(f"{base}/api/work?ms=200", timeout=10)
                with lock:
                    stats[status] += 1
                    if "served_by" in body:
                        hosts.add(body["served_by"])
            except Exception:
                with lock:
                    stats["error"] += 1

    threads = [threading.Thread(target=worker, daemon=True) for _ in range(workers)]
    for t in threads:
        t.start()
    while any(t.is_alive() for t in threads):
        time.sleep(10)
        with lock:
            print(f"    已完成 {sum(stats.values())} 个请求，状态 {dict(stats)}，见过的副本数 {len(hosts)}")


def main() -> None:
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)
    base = sys.argv[1].rstrip("/")
    show_spread(base)
    if "--load" in sys.argv:
        seconds = int(sys.argv[sys.argv.index("--load") + 1])
        load(base, seconds)


if __name__ == "__main__":
    main()
