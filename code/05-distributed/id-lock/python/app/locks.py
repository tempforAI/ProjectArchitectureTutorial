"""手写 Redis 分布式锁：SET NX PX 加锁 + 看门狗续期 + Lua 脚本释放"""
import threading
import time
import uuid

import redis

# 释放：只有锁的值还是自己的令牌，才删除。判断和删除必须在一个 Lua 脚本里，保证原子
RELEASE_LUA = """
if redis.call('get', KEYS[1]) == ARGV[1] then
    return redis.call('del', KEYS[1])
end
return 0
"""
# 续期：同样先确认锁还是自己的
RENEW_LUA = """
if redis.call('get', KEYS[1]) == ARGV[1] then
    return redis.call('pexpire', KEYS[1], ARGV[2])
end
return 0
"""


class RedisLock:
    def __init__(self, r: redis.Redis, key: str, ttl_ms: int = 30000, watchdog: bool = True):
        self.r, self.key, self.ttl_ms, self.watchdog = r, key, ttl_ms, watchdog
        self.token = uuid.uuid4().hex          # 每次加锁一个唯一令牌，用来认出「这把锁是不是我的」
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def try_lock(self, wait_ms: int = 0) -> bool:
        deadline = time.monotonic() + wait_ms / 1000
        while True:
            # SET key token NX PX ttl：不存在才设置，并且一条命令同时带上过期时间
            if self.r.set(self.key, self.token, nx=True, px=self.ttl_ms):
                if self.watchdog:
                    self._start_watchdog()
                return True
            if time.monotonic() >= deadline:
                return False
            time.sleep(0.02)

    def _start_watchdog(self) -> None:
        def renew():
            # 每过 ttl 的三分之一续一次期：业务还在跑，锁就不会过期；进程挂了，没人续期，锁到期自动释放
            while not self._stop.wait(self.ttl_ms / 3 / 1000):
                if not self.r.eval(RENEW_LUA, 1, self.key, self.token, self.ttl_ms):
                    return                                  # 锁已经不是自己的了，别再续
        self._thread = threading.Thread(target=renew, daemon=True)
        self._thread.start()

    def unlock(self) -> bool:
        """正确的释放：Lua 脚本比对令牌再删"""
        self._stop.set()
        return bool(self.r.eval(RELEASE_LUA, 1, self.key, self.token))

    def unsafe_unlock(self) -> bool:
        """错误的释放：直接 DEL，不管锁现在是谁的"""
        self._stop.set()
        return bool(self.r.delete(self.key))
