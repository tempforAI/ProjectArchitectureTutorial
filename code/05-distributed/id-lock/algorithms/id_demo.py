"""
分布式 ID 算法对比（单文件，不需要任何中间件）：雪花算法、时钟回拨、workerId 冲突、号段模式（双 buffer）。

为了每次输出都一样，这里用「模拟时钟」代替真实时间，单位毫秒。
运行：python id_demo.py
"""

EPOCH = 1735689600000          # 自定义纪元：2025-01-01 00:00:00 UTC，41 位时间戳能用约 69 年
WORKER_BITS, SEQ_BITS = 10, 12
MAX_SEQ = (1 << SEQ_BITS) - 1  # 4095：同一毫秒最多 4096 个
MAX_BACKWARD_MS = 5            # 回拨 5 毫秒以内：等一等；超过：拒绝发号


class Clock:
    """模拟时钟：可以前进，也可以被 NTP「拨回去」"""

    def __init__(self, now_ms: int):
        self.now = now_ms

    def millis(self) -> int:
        return self.now

    def sleep(self, ms: int) -> None:
        self.now += ms


class Snowflake:
    """64 位 = 1 位符号 + 41 位时间戳 + 10 位机器号 + 12 位序列号"""

    def __init__(self, worker_id: int, clock: Clock):
        assert 0 <= worker_id < (1 << WORKER_BITS)
        self.worker_id, self.clock = worker_id, clock
        self.last_ts, self.seq = -1, 0
        self.log: list[str] = []

    def next_id(self) -> int:
        ts = self.clock.millis()
        if ts < self.last_ts:                                   # 时钟回拨了
            back = self.last_ts - ts
            if back > MAX_BACKWARD_MS:
                raise RuntimeError(f"时钟回拨 {back} 毫秒，超过 {MAX_BACKWARD_MS} 毫秒，拒绝发号")
            self.log.append(f"时钟回拨 {back} 毫秒，不超过 {MAX_BACKWARD_MS} 毫秒：等 {back} 毫秒再发")
            self.clock.sleep(back)                              # 等时钟追上来
            ts = self.clock.millis()
        if ts == self.last_ts:
            self.seq = (self.seq + 1) & MAX_SEQ
            if self.seq == 0:                                   # 这一毫秒的 4096 个用完了，等下一毫秒
                while ts <= self.last_ts:
                    self.clock.sleep(1)
                    ts = self.clock.millis()
        else:
            self.seq = 0
        self.last_ts = ts
        return ((ts - EPOCH) << (WORKER_BITS + SEQ_BITS)) | (self.worker_id << SEQ_BITS) | self.seq


def decode(id_: int) -> str:
    ts = (id_ >> (WORKER_BITS + SEQ_BITS)) + EPOCH
    worker = (id_ >> SEQ_BITS) & ((1 << WORKER_BITS) - 1)
    seq = id_ & MAX_SEQ
    return f"时间戳 {ts}，机器 {worker}，序列 {seq}"


class SegmentIdGenerator:
    """号段模式（美团 Leaf-segment 的思路）：一次从数据库领一段号，用完再领；用掉 10% 时提前把下一段领好（双 buffer）"""

    def __init__(self, step: int):
        self.step = step
        self.db_max_id = 0            # 模拟数据库里 leaf_alloc 表的 max_id
        self.db_calls = 0
        self.current: list[int] = []  # [起, 止, 下一个]
        self.next_segment: list[int] | None = None
        self.log: list[str] = []

    def _load_segment(self) -> list[int]:
        # 真实场景：UPDATE leaf_alloc SET max_id = max_id + step WHERE biz_tag = 'order'; SELECT max_id ...
        # 这两句在一个事务里，多台机器同时领也不会领到同一段
        self.db_calls += 1
        self.db_max_id += self.step
        start, end = self.db_max_id - self.step + 1, self.db_max_id
        self.log.append(f"[数据库] 第 {self.db_calls} 次：max_id = max_id + {self.step}，领到号段 [{start}, {end}]")
        return [start, end, start]

    def next_id(self) -> int:
        if not self.current:
            self.current = self._load_segment()
        if self.current[2] > self.current[1]:                       # 当前号段用完了：切到预加载好的那段
            self.current, self.next_segment = self.next_segment or self._load_segment(), None
            self.log.append(f"切换到号段 [{self.current[0]}, {self.current[1]}]，不用等数据库")
        id_ = self.current[2]
        self.current[2] += 1
        used = self.current[2] - self.current[0]
        if self.next_segment is None and used >= self.step * 0.1:   # 用掉 10%：提前领下一段（真实场景是异步线程）
            self.next_segment = self._load_segment()
        return id_

    def restart(self) -> None:
        dropped = self.current[1] - self.current[2] + 1
        if self.next_segment:
            dropped += self.next_segment[1] - self.next_segment[0] + 1
        self.log.append(f"服务重启：内存里没用完的 {dropped} 个号作废")
        self.current, self.next_segment = [], None


def title(t: str) -> None:
    print("\n" + "=" * 64 + "\n" + t + "\n" + "=" * 64)


def main() -> None:
    title("1) 雪花算法：同一毫秒连发 3 个，下一毫秒再发 2 个")
    clock = Clock(EPOCH + 86_400_000)              # 纪元后第一天
    sf = Snowflake(worker_id=3, clock=clock)
    ids = []
    for i in range(5):
        if i == 3:
            clock.sleep(1)
        ids.append(sf.next_id())
        print(f"   {ids[-1]}  →  {decode(ids[-1])}")
    print(f"   趋势递增：{all(a < b for a, b in zip(ids, ids[1:]))}")

    title("2) 时钟回拨：NTP 把时间往回拨")
    clock.now -= 3
    print(f"   回拨 3 毫秒后发号：{sf.next_id()}")
    for line in sf.log:
        print(f"   {line}")
    clock.now -= 200
    try:
        sf.next_id()
    except RuntimeError as e:
        print(f"   回拨 200 毫秒后发号：失败，{e}")

    title("3) 两台机器配了同一个 workerId：同一毫秒发出的 ID 一模一样")
    shared = Clock(EPOCH + 86_400_000 + 500)
    a, b = Snowflake(7, shared), Snowflake(7, shared)
    ida, idb = a.next_id(), b.next_id()
    print(f"   机器 A：{ida}\n   机器 B：{idb}\n   重复：{ida == idb}")

    title("4) 号段模式：每次领 10 个，用掉 10% 就预加载下一段")
    gen = SegmentIdGenerator(step=10)
    got = [gen.next_id() for _ in range(25)]
    for line in gen.log:
        print(f"   {line}")
    print(f"   发出的 ID：{got[0]} 到 {got[-1]}，共 {len(got)} 个，访问数据库 {gen.db_calls} 次")
    gen.log.clear()
    gen.restart()
    after = gen.next_id()
    for line in gen.log:
        print(f"   {line}")
    print(f"   重启后第一个 ID：{after}（不连续，但绝不重复）")


if __name__ == "__main__":
    main()
