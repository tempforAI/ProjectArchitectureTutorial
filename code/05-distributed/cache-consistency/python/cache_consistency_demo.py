"""
缓存一致性：并发下几种「更新顺序」会不会留下脏数据？可复现的演示。

运行：python cache_consistency_demo.py
只用 Python 标准库，不需要 Redis 和 MySQL：
  - Database：一个故意很慢的「数据库」，每次写入会追加一条 binlog（变更日志）
  - Cache：一个「缓存」（行为和 Redis 的 GET / SET / DEL 一样），可以模拟删除失败
两个请求用两个线程并发执行，用 sleep 精确制造「最倒霉的时机」，所以每次运行结果都一样。

故事背景：商品 1 号原价 100 元，运营把它改成 200 元，同时有顾客在看这个商品。
"""
from __future__ import annotations

import threading
import time

KEY = "product:1:price"
T0 = 0.0
_print_lock = threading.Lock()

# 时间单位：毫秒。所有「慢」都是 50 毫秒的整数倍，输出时按 50 毫秒取整，结果稳定可复现
SLOW_WRITE_MS = 200        # 写数据库比较慢（加锁、写日志、刷盘……）
PAUSE_MS = 300             # 某个请求被「卡住」一会儿（GC 停顿、网络抖动、线程切换）


def now_ms() -> int:
    return round((time.perf_counter() - T0) * 1000 / 50) * 50


def log(who: str, msg: str) -> None:
    with _print_lock:
        print(f"   t={now_ms():>4}ms  {who:<10} {msg}")


def sleep_ms(ms: int) -> None:
    time.sleep(ms / 1000)


class Database:
    """模拟数据库：写入慢；每次写入都追加一条 binlog，给「订阅 binlog」的方案用"""

    def __init__(self, value: int):
        self.data = {KEY: value}
        self.binlog: list[tuple[str, int]] = []
        self.cond = threading.Condition()

    def read(self, key: str) -> int:
        return self.data[key]

    def write(self, key: str, value: int, cost_ms: int = 0) -> None:
        sleep_ms(cost_ms)
        with self.cond:
            self.data[key] = value
            self.binlog.append((key, value))     # MySQL 每次提交事务都会写 binlog
            self.cond.notify_all()


class Cache:
    """模拟 Redis：fail_deletes > 0 时，接下来的几次 DEL 会失败（比如网络抖动、Redis 正在主从切换）"""

    def __init__(self):
        self.data: dict[str, int] = {}
        self.fail_deletes = 0
        self.lock = threading.Lock()

    def get(self, key: str):
        with self.lock:
            return self.data.get(key)

    def set(self, key: str, value: int) -> None:
        with self.lock:
            self.data[key] = value

    def delete(self, key: str) -> None:
        with self.lock:
            if self.fail_deletes > 0:
                self.fail_deletes -= 1
                raise ConnectionError("删除缓存失败：连接 Redis 超时")
            self.data.pop(key, None)


# ---------------------------------------------------------------------------
# 读请求：标准的 Cache-Aside 读法（4.1 节讲过）
# ---------------------------------------------------------------------------
def read_through(cache: Cache, db: Database, who: str, pause_before_set_ms: int = 0) -> int:
    v = cache.get(KEY)
    if v is not None:
        log(who, f"读缓存：命中 → {v}")
        return v
    v = db.read(KEY)
    log(who, f"读缓存：没命中 → 读数据库 = {v}")
    if pause_before_set_ms:
        log(who, f"……被卡住了 {pause_before_set_ms} 毫秒（比如 GC 停顿）")
        sleep_ms(pause_before_set_ms)
    cache.set(KEY, v)
    log(who, f"把 {v} 写回缓存")
    return v


def run(title: str, db: Database, cache: Cache, writer, reader=None, wait_ms: int = 0) -> tuple[int, int]:
    global T0
    print("\n" + "=" * 70 + f"\n{title}\n" + "=" * 70)
    T0 = time.perf_counter()
    threads = [threading.Thread(target=writer)]
    if reader:
        threads.append(threading.Thread(target=reader))
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    sleep_ms(wait_ms)
    d, c = db.read(KEY), cache.get(KEY)
    if c is None or c == d:
        verdict = f"✅ 一致（缓存{'为空，下次读会加载新值' if c is None else '和数据库相同'}）"
    else:
        verdict = "❌ 脏数据！缓存和数据库不一样，而且会一直错到缓存过期"
    print(f"   最终：数据库 = {d}，缓存 = {c if c is not None else '（空）'}  {verdict}")
    return d, c


# ---------------------------------------------------------------------------
# 场景 1：先改数据库，再「更新」缓存（两个写请求并发）
# ---------------------------------------------------------------------------
def scene_update_cache():
    db, cache = Database(100), Cache()
    cache.set(KEY, 100)

    def writer_a():
        db.write(KEY, 150)
        log("写请求A", "改数据库为 150")
        log("写请求A", f"……被卡住了 {PAUSE_MS} 毫秒")
        sleep_ms(PAUSE_MS)
        cache.set(KEY, 150)
        log("写请求A", "更新缓存为 150")

    def writer_b():
        sleep_ms(50)
        db.write(KEY, 200)
        log("写请求B", "改数据库为 200")
        cache.set(KEY, 200)
        log("写请求B", "更新缓存为 200")

    return run("场景 1：先改数据库，再「更新」缓存（A 改成 150，B 紧接着改成 200）", db, cache, writer_a, writer_b)


# ---------------------------------------------------------------------------
# 场景 2：先删缓存，再改数据库（一写一读并发）
# ---------------------------------------------------------------------------
def scene_delete_then_update(double_delete: bool = False):
    db, cache = Database(100), Cache()
    cache.set(KEY, 100)

    def writer():
        cache.delete(KEY)
        log("写请求A", "删缓存")
        db.write(KEY, 200, cost_ms=SLOW_WRITE_MS)
        log("写请求A", f"改数据库为 200（写入花了 {SLOW_WRITE_MS} 毫秒）")
        if double_delete:
            log("写请求A", f"等 {PAUSE_MS} 毫秒后再删一次（延迟双删）")
            sleep_ms(PAUSE_MS)
            cache.delete(KEY)
            log("写请求A", "第二次删缓存")

    def reader():
        sleep_ms(50)
        read_through(cache, db, "读请求B")

    name = "场景 4：延迟双删（删缓存 → 改数据库 → 等一会儿 → 再删一次）" if double_delete \
        else "场景 2：先删缓存，再改数据库"
    return run(name, db, cache, writer, reader)


# ---------------------------------------------------------------------------
# 场景 3：先改数据库，再删缓存（Cache-Aside 推荐做法），以及它的极端情况
# ---------------------------------------------------------------------------
def scene_update_then_delete(extreme: bool = False, double_delete: bool = False):
    db, cache = Database(100), Cache()
    if not extreme:
        cache.set(KEY, 100)          # 普通情况：缓存里有旧值
    # 极端情况：缓存刚好过期（是空的），读请求读完数据库后被卡住，迟迟没写回缓存

    def writer():
        if extreme:
            sleep_ms(50)
        db.write(KEY, 200, cost_ms=0 if extreme else SLOW_WRITE_MS)
        log("写请求A", "改数据库为 200")
        cache.delete(KEY)
        log("写请求A", "删缓存")
        if double_delete:
            log("写请求A", f"把「{PAUSE_MS + 200} 毫秒后再删一次」交给延迟任务")
            sleep_ms(PAUSE_MS + 200)
            cache.delete(KEY)
            log("延迟任务", "第二次删缓存")

    def reader():
        if extreme:
            read_through(cache, db, "读请求B", pause_before_set_ms=PAUSE_MS)
        else:
            sleep_ms(50)
            read_through(cache, db, "读请求B")       # 这时读到的是旧缓存，只错这一小会儿
            sleep_ms(SLOW_WRITE_MS)
            read_through(cache, db, "读请求B")       # A 删完缓存后再读，拿到新值

    if double_delete:
        name = "场景 5：先改数据库再删缓存 + 延迟双删，专治场景 3b 的极端情况"
    elif extreme:
        name = "场景 3b：先改数据库，再删缓存，极端情况（缓存刚好过期 + 读请求被卡住）"
    else:
        name = "场景 3a：先改数据库，再删缓存（Cache-Aside 推荐做法）"
    return run(name, db, cache, writer, reader)


# ---------------------------------------------------------------------------
# 场景 6：删缓存失败了怎么办？订阅 binlog（Canal 思路）+ 重试
# ---------------------------------------------------------------------------
def scene_delete_fails(use_binlog: bool):
    db, cache = Database(100), Cache()
    cache.set(KEY, 100)
    cache.fail_deletes = 2           # 接下来 2 次删除都会失败

    def writer():
        db.write(KEY, 200)
        log("写请求A", "改数据库为 200")
        if use_binlog:
            log("写请求A", "业务代码不管缓存了，直接返回")
            return
        try:
            cache.delete(KEY)
        except ConnectionError as e:
            log("写请求A", f"❗ {e}，没有重试，就这么算了")

    def binlog_subscriber():
        """
        模拟 Canal：把自己伪装成 MySQL 的从库，实时拿到 binlog，
        每看到一条变更，就去删对应的缓存；删失败就退避重试，直到成功。
        真实项目里通常是：Canal / Debezium → Kafka → 「缓存清理服务」消费并删除。
        """
        with db.cond:
            db.cond.wait_for(lambda: db.binlog, timeout=2)
            key, value = db.binlog[0]
        sleep_ms(50)                 # binlog 从主库传到订阅者，通常有几十毫秒的延迟
        log("binlog订阅", f"收到 binlog：{key} 变成了 {value}")
        for attempt in range(1, 6):
            try:
                cache.delete(key)
                log("binlog订阅", f"第 {attempt} 次删缓存：成功")
                return
            except ConnectionError as e:
                log("binlog订阅", f"第 {attempt} 次删缓存：{e}，100 毫秒后重试")
                sleep_ms(100)

    if use_binlog:
        return run("场景 6b：订阅 binlog 删缓存（Canal 思路），失败自动重试", db, cache, writer,
                   binlog_subscriber)
    return run("场景 6a：先改数据库再删缓存，但删缓存失败了", db, cache, writer)


if __name__ == "__main__":
    import sys
    sys.stdout.reconfigure(encoding="utf-8")   # 避免 Windows 终端下中文乱码
    results = [
        ("1  先改库，再更新缓存", scene_update_cache()),
        ("2  先删缓存，再改库", scene_delete_then_update()),
        ("3a 先改库，再删缓存（推荐）", scene_update_then_delete()),
        ("3b 先改库再删缓存的极端情况", scene_update_then_delete(extreme=True)),
        ("4  延迟双删（先删缓存那一派）", scene_delete_then_update(double_delete=True)),
        ("5  先改库再删 + 延迟双删", scene_update_then_delete(extreme=True, double_delete=True)),
        ("6a 删缓存失败、不重试", scene_delete_fails(use_binlog=False)),
        ("6b 订阅 binlog + 重试", scene_delete_fails(use_binlog=True)),
    ]
    print("\n" + "=" * 70 + "\n汇总\n" + "=" * 70)
    for name, (d, c) in results:
        ok = c is None or c == d
        print(f"   {'✅' if ok else '❌'} {name:<20} 数据库={d}  缓存={c if c is not None else '（空）'}")
