"""
事件存储：整个系统唯一的「真相」。

规矩只有三条：
  1. 只追加：新事件写在文件末尾，一行一个 JSON。
  2. 不修改、不删除：写错了也不改，而是再追加一个「更正」事件，就像会计记账。
  3. 追加时检查版本号：你以为订单现在是第 3 版，结果别人已经写到第 4 版了，就拒绝，
     这叫乐观并发控制，防止两个请求基于同一个旧状态做出互相矛盾的决定。

真实项目里，这个类可以换成 EventStoreDB，或者 PostgreSQL 里一张
(stream_id, version) 带唯一约束的表。
"""
import json
import os
import threading
import uuid
from datetime import datetime, timezone
from typing import Callable

from .errors import ApiError


class EventStore:
    def __init__(self, path: str):
        self.path = path
        self._lock = threading.Lock()
        # 内存索引只是为了读得快；它完全可以从文件重新算出来
        self._all: list[dict] = []
        self._by_order: dict[str, list[dict]] = {}
        self._subscribers: list[Callable[[dict], None]] = []
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        if os.path.exists(path):
            with open(path, encoding="utf-8") as f:
                for line in f:
                    if line.strip():
                        self._index(json.loads(line))
        self._order_counter = len(self._by_order)

    def next_order_id(self) -> str:
        """生成一个好认的订单号：ORD-1001、ORD-1002……"""
        with self._lock:
            self._order_counter += 1
            return f"ORD-{1000 + self._order_counter}"

    def append(self, order_id: str, expected_version: int, events: list[tuple[str, dict]]) -> list[dict]:
        """追加事件。expected_version 是调用方「以为」的当前版本，新订单是 0"""
        with self._lock:
            current = len(self._by_order.get(order_id, []))
            if current != expected_version:
                raise ApiError(409, f"版本冲突：你基于第 {expected_version} 版做的决定，"
                                    f"但订单 {order_id} 已经是第 {current} 版了，请重新读取后再试")
            saved = []
            for event_type, data in events:
                current += 1
                saved.append({
                    "seq": len(self._all) + len(saved) + 1,
                    "eventId": str(uuid.uuid4()),
                    "orderId": order_id,
                    "version": current,
                    "type": event_type,
                    "data": data,
                    "occurredAt": datetime.now(timezone.utc).isoformat(),
                })
            # 先落盘，再更新内存，再通知订阅者：顺序不能反
            with open(self.path, "a", encoding="utf-8") as f:
                for e in saved:
                    f.write(json.dumps(e, ensure_ascii=False) + "\n")
                f.flush()
                os.fsync(f.fileno())
            for e in saved:
                self._index(e)
        # 通知放在锁外：投影慢一点也不会卡住写入
        for e in saved:
            for s in self._subscribers:
                s(e)
        return saved

    def load(self, order_id: str) -> list[dict]:
        """读出某个订单的全部事件（按版本号排好）"""
        with self._lock:
            return list(self._by_order.get(order_id, []))

    def read_all(self) -> list[dict]:
        """读出全部事件（按全局序号排好），重建投影时用"""
        with self._lock:
            return list(self._all)

    def head(self) -> int:
        with self._lock:
            return len(self._all)

    def subscribe(self, fn: Callable[[dict], None]) -> None:
        self._subscribers.append(fn)

    def reset(self) -> None:
        """只给演示用：清空全部事件。真实系统里永远不会有这个接口"""
        with self._lock:
            if os.path.exists(self.path):
                os.remove(self.path)
            self._all.clear()
            self._by_order.clear()
            self._order_counter = 0

    def _index(self, e: dict) -> None:
        self._all.append(e)
        self._by_order.setdefault(e["orderId"], []).append(e)
