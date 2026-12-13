"""分布式 ID：雪花算法（workerId 从 ZooKeeper 领）+ 号段模式（数据库 leaf_alloc 表）"""
import sqlite3
import threading
import time

EPOCH = 1735689600000          # 自定义纪元：2025-01-01 00:00:00 UTC
WORKER_BITS, SEQ_BITS = 10, 12
MAX_SEQ = (1 << SEQ_BITS) - 1
MAX_BACKWARD_MS = 5


class Snowflake:
    """64 位 = 1 位符号 + 41 位时间戳 + 10 位机器号 + 12 位序列号"""

    def __init__(self, worker_id: int):
        self.worker_id = worker_id % (1 << WORKER_BITS)
        self.last_ts, self.seq = -1, 0
        self.lock = threading.Lock()

    def next_id(self) -> int:
        with self.lock:
            ts = int(time.time() * 1000)
            if ts < self.last_ts:
                back = self.last_ts - ts
                if back > MAX_BACKWARD_MS:
                    raise RuntimeError(f"时钟回拨 {back} 毫秒，拒绝发号")
                time.sleep(back / 1000)                     # 回拨不多：等时钟追上来
                ts = int(time.time() * 1000)
            if ts == self.last_ts:
                self.seq = (self.seq + 1) & MAX_SEQ
                if self.seq == 0:                           # 这一毫秒用完了，自旋到下一毫秒
                    while ts <= self.last_ts:
                        ts = int(time.time() * 1000)
            else:
                self.seq = 0
            self.last_ts = ts
            return ((ts - EPOCH) << (WORKER_BITS + SEQ_BITS)) | (self.worker_id << SEQ_BITS) | self.seq


def decode(id_: int) -> dict:
    return {"id": id_, "timestamp": (id_ >> (WORKER_BITS + SEQ_BITS)) + EPOCH,
            "workerId": (id_ >> SEQ_BITS) & ((1 << WORKER_BITS) - 1), "sequence": id_ & MAX_SEQ}


class SegmentIdGenerator:
    """号段模式：一次从 leaf_alloc 表领 step 个号；用掉 10% 就提前领下一段（Leaf 用异步线程，这里为了好懂同步领）"""

    def __init__(self, biz_tag: str, step: int):
        self.biz_tag, self.step = biz_tag, step
        self.db = sqlite3.connect(":memory:", check_same_thread=False, isolation_level=None)
        self.lock = threading.Lock()
        self.reset()

    def reset(self) -> None:
        with self.lock:
            self.db.execute("DROP TABLE IF EXISTS leaf_alloc")
            self.db.execute("CREATE TABLE leaf_alloc (biz_tag TEXT PRIMARY KEY, max_id INTEGER NOT NULL, step INTEGER NOT NULL)")
            self.db.execute("INSERT INTO leaf_alloc VALUES (?, 0, ?)", (self.biz_tag, self.step))
            self.current, self.next_segment, self.db_calls = None, None, 0

    def _load_segment(self) -> list[int]:
        # UPDATE 和 SELECT 放在一个事务里：多台机器同时领，数据库的行锁保证每台领到不同的段
        self.db.execute("BEGIN IMMEDIATE")
        self.db.execute("UPDATE leaf_alloc SET max_id = max_id + step WHERE biz_tag = ?", (self.biz_tag,))
        max_id, step = self.db.execute("SELECT max_id, step FROM leaf_alloc WHERE biz_tag = ?", (self.biz_tag,)).fetchone()
        self.db.execute("COMMIT")
        self.db_calls += 1
        return [max_id - step + 1, max_id, max_id - step + 1]        # [起, 止, 下一个]

    def next_id(self) -> int:
        with self.lock:
            if self.current is None:
                self.current = self._load_segment()
            if self.current[2] > self.current[1]:                  # 当前段用完：切到预加载好的下一段
                self.current, self.next_segment = self.next_segment or self._load_segment(), None
            id_ = self.current[2]
            self.current[2] += 1
            if self.next_segment is None and self.current[2] - self.current[0] >= self.step * 0.1:
                self.next_segment = self._load_segment()
            return id_
