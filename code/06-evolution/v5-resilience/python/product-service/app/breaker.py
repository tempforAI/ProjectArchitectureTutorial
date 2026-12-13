"""
v5 新增：一个手写的熔断器，规则和 Java 版用的 Resilience4j 配置完全一样，方便对照理解。
（Python 生产环境可以用 pybreaker、aiobreaker 这类库，或者交给 Istio 这类服务网格在网络层做。）

三种状态：
  CLOSED    正常放行，记录最近 10 次调用的结果；
  OPEN      最近至少 5 次里，失败（含超时）或慢调用（超过 0.5 秒）占一半以上 → 打开。
            打开后 5 秒内所有调用直接失败，根本不去请求对方，几乎不花时间；
  HALF_OPEN 5 秒到了，放 2 个请求过去试探：都成功就关闭，有一个失败就再打开 5 秒。
"""
from __future__ import annotations

import threading
import time
from collections import deque


class BreakerOpenError(Exception):
    """熔断器打开，请求没有发出去"""


class CircuitBreaker:
    def __init__(self, name: str, window: int = 10, min_calls: int = 5, failure_rate: float = 0.5,
                 slow_seconds: float = 0.5, slow_rate: float = 0.5, open_seconds: float = 5,
                 half_open_calls: int = 2, ignore: tuple[type[BaseException], ...] = ()):
        self.name = name
        self.window, self.min_calls = window, min_calls
        self.failure_rate, self.slow_seconds, self.slow_rate = failure_rate, slow_seconds, slow_rate
        self.open_seconds, self.half_open_calls = open_seconds, half_open_calls
        self.ignore = ignore              # 这些异常是业务结果（比如库存不足），不算故障
        self.state = "CLOSED"
        self._results: deque[tuple[bool, bool]] = deque(maxlen=window)   # (失败了吗, 慢吗)
        self._opened_at = 0.0
        self._trial_left = 0
        self._trial_ok = 0
        self._lock = threading.Lock()

    def call(self, fn, *args, **kwargs):
        with self._lock:
            if self.state == "OPEN":
                if time.monotonic() - self._opened_at < self.open_seconds:
                    raise BreakerOpenError(f"{self.name}熔断中")
                self.state, self._trial_left, self._trial_ok = "HALF_OPEN", self.half_open_calls, 0
            if self.state == "HALF_OPEN":
                if self._trial_left == 0:            # 试探名额用完了，其余请求继续拒绝
                    raise BreakerOpenError(f"{self.name}熔断中")
                self._trial_left -= 1
        start = time.monotonic()
        try:
            result = fn(*args, **kwargs)
        except self.ignore:
            self._record(False, time.monotonic() - start)
            raise
        except Exception:
            self._record(True, time.monotonic() - start)
            raise
        self._record(False, time.monotonic() - start)
        return result

    def _record(self, failed: bool, seconds: float) -> None:
        slow = seconds > self.slow_seconds
        with self._lock:
            if self.state == "HALF_OPEN":
                if failed or slow:
                    self._open()
                else:
                    self._trial_ok += 1
                    if self._trial_ok >= self.half_open_calls:
                        self.state = "CLOSED"
                        self._results.clear()
                return
            if self.state != "CLOSED":
                return
            self._results.append((failed, slow))
            n = len(self._results)
            if n < self.min_calls:
                return
            failures = sum(1 for f, _ in self._results if f) / n
            slows = sum(1 for _, s in self._results if s) / n
            if failures >= self.failure_rate or slows >= self.slow_rate:
                self._open()

    def _open(self) -> None:
        self.state = "OPEN"
        self._opened_at = time.monotonic()
        self._results.clear()
