"""
进程内事件总线：模块之间「广播」用。仿照 Spring Modulith 的做法：

1. publish() 在发布者的事务里，给每个订阅者在 event_publication 表里记一行（和业务数据同一个事务，要么都成功，要么都没有）；
2. 事务提交以后，才在后台线程里调用订阅者（发布者不用等，订阅者失败也不会让发布者回滚）；
3. 订阅者成功执行完，才把这一行标记为完成；失败的留在表里，可以用 resubmit() 重新投递。

另外还支持 sync=True 的同步订阅（立刻、在同一个线程里调用），本例只给「演示用的重置」使用。
"""
from __future__ import annotations

import dataclasses
import json
import time
import traceback
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Callable

from . import db

_executor = ThreadPoolExecutor(max_workers=4, thread_name_prefix="event")
_async_subs: dict[type, list[tuple[str, Callable[[Any], None]]]] = {}
_sync_subs: dict[type, list[Callable[[Any], None]]] = {}
_types: dict[str, type] = {}

with db.transaction() as c:
    c.execute("""CREATE TABLE event_publication (id INTEGER PRIMARY KEY AUTOINCREMENT, listener TEXT,
                 event_type TEXT, payload TEXT, completed REAL)""")


def subscribe(event_type: type, handler: Callable[[Any], None], sync: bool = False) -> None:
    _types[event_type.__name__] = event_type
    if sync:
        _sync_subs.setdefault(event_type, []).append(handler)
    else:
        listener = f"{handler.__module__}.{handler.__name__}"
        _async_subs.setdefault(event_type, []).append((listener, handler))


def publish(event: Any) -> None:
    for h in _sync_subs.get(type(event), []):
        h(event)
    subs = _async_subs.get(type(event), [])
    if not subs:
        return
    if not db.in_transaction():
        raise RuntimeError("publish() 必须在事务里调用")
    payload = json.dumps(dataclasses.asdict(event), ensure_ascii=False)
    with db.transaction() as c:
        for listener, handler in subs:
            cur = c.execute("INSERT INTO event_publication (listener, event_type, payload) VALUES (?, ?, ?)",
                            (listener, type(event).__name__, payload))
            pub_id = cur.lastrowid
            # 事务提交以后才投递；如果下单事务回滚了，这条记录和这次投递都不会发生
            db.after_commit(lambda h=handler, e=event, pid=pub_id: _executor.submit(_deliver, pid, h, e))


def _deliver(pub_id: int, handler: Callable[[Any], None], event: Any) -> None:
    try:
        with db.transaction() as c:          # 订阅者在自己的新事务里运行
            handler(event)
            c.execute("UPDATE event_publication SET completed = ? WHERE id = ?", (time.time(), pub_id))
    except Exception as e:  # noqa: BLE001  失败的事件留在表里，等待重新投递
        print(f"[events] 投递失败，稍后可重发：{e}")
        if not str(e):
            traceback.print_exc()


def incomplete() -> list[dict]:
    return [{"listener": r["listener"], "eventType": r["event_type"]}
            for r in db.query("SELECT listener, event_type FROM event_publication WHERE completed IS NULL")]


def resubmit() -> int:
    """把所有还没成功处理的事件重新投递一次（同步执行完再返回，方便演示）"""
    rows = db.query("SELECT id, listener, event_type, payload FROM event_publication WHERE completed IS NULL")
    for r in rows:
        etype = _types[r["event_type"]]
        handler = next(h for lid, h in _async_subs[etype] if lid == r["listener"])
        _deliver(r["id"], handler, etype(**json.loads(r["payload"])))
    return len(rows)


def clear() -> None:
    with db.transaction() as c:
        c.execute("DELETE FROM event_publication")
