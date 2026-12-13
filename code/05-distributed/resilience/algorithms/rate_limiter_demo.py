"""
三种限流算法：固定窗口、滑动窗口、令牌桶。单文件可运行：python rate_limiter_demo.py

对应正文：chapters/05-distributed/05-rate-limit-circuit-breaker.md 的 5.5.3 节

为了让每次运行结果都一样，这里不用真实时间，而是把「请求到达的时刻」直接传进去（单位：毫秒，用整数避免浮点误差）。
真实代码里把 now 换成 time.monotonic_ns() // 1_000_000 就行，Java 版是 System.nanoTime() / 1_000_000。
单机限流这样写就够了；多台机器共享一个限额时，把状态放进 Redis，用 Lua 脚本保证原子（正文有写法）。
"""
from __future__ import annotations

from collections import deque


class FixedWindow:
    """固定窗口：每个整秒一个计数器，超过 limit 就拒绝。最简单，但窗口交界处会放过 2 倍流量"""

    def __init__(self, limit: int, window_ms: int = 1000):
        self.limit, self.window = limit, window_ms
        self.current_window = -1
        self.count = 0

    def allow(self, now: int) -> bool:
        w = now // self.window          # 现在属于第几个窗口
        if w != self.current_window:         # 进入新窗口，计数清零
            self.current_window, self.count = w, 0
        if self.count < self.limit:
            self.count += 1
            return True
        return False


class SlidingWindowLog:
    """滑动窗口（日志版）：记下最近一个窗口内每个请求的时间，任意时刻往回看 1 秒都不超过 limit"""

    def __init__(self, limit: int, window_ms: int = 1000):
        self.limit, self.window = limit, window_ms
        self.log: deque[int] = deque()

    def allow(self, now: int) -> bool:
        while self.log and self.log[0] <= now - self.window:   # 扔掉 1 秒以前的记录
            self.log.popleft()
        if len(self.log) < self.limit:
            self.log.append(now)
            return True
        return False


class TokenBucket:
    """令牌桶：桶里最多 capacity 个令牌，每秒补 rate 个；请求拿到令牌才放行。允许一定的突发"""

    def __init__(self, capacity: int, rate_per_second: int):
        self.capacity, self.rate = capacity, rate_per_second
        self.tokens = float(capacity)        # 一开始是满的
        self.last = 0

    def allow(self, now: int) -> bool:
        # 不用后台线程定时加令牌：每次请求来时，按流逝的时间一次性补上（惰性计算）
        self.tokens = min(self.capacity, self.tokens + (now - self.last) * self.rate / 1000)
        self.last = now
        if self.tokens >= 1:
            self.tokens -= 1
            return True
        return False


def run(title: str, times: list[int]) -> None:
    print("\n" + "=" * 64 + f"\n{title}\n" + "=" * 64)
    limiters = [("固定窗口", FixedWindow(5)), ("滑动窗口", SlidingWindowLog(5)), ("令牌桶", TokenBucket(5, 5))]
    passed = {name: [lim.allow(t) for t in times] for name, lim in limiters}
    # 按到达时刻分组打印：同一时刻来了几个，每种算法各放行了几个
    groups: dict[int, list[int]] = {}
    for i, t in enumerate(times):
        groups.setdefault(t, []).append(i)
    for t, idx in groups.items():
        counts = "，".join(f"{name} {sum(passed[name][i] for i in idx)}" for name, _ in limiters)
        print(f"   {t / 1000:.1f} 秒 来 {len(idx):>2} 个 → 放行：{counts}")
    total = "，".join(f"{name} {sum(passed[name])}" for name, _ in limiters)
    print(f"   合计 {len(times)} 个 → 放行：{total}")


if __name__ == "__main__":
    import sys
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    print("规则：每秒最多 5 个请求（令牌桶：容量 5，每秒补 5 个）")

    run("1) 窗口交界：0.9 秒来 5 个，1.1 秒又来 5 个（0.2 秒内 10 个）",
        [900] * 5 + [1100] * 5)

    run("2) 突发流量：0 秒一下子来 20 个，之后每 0.1 秒来 1 个",
        [0] * 20 + [100 * i for i in range(1, 11)])

    run("3) 平稳流量：每 0.2 秒来 1 个，共 2 秒",
        [200 * i for i in range(10)])
