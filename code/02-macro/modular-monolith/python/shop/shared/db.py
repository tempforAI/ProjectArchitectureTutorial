"""
数据库连接与事务。用 SQLite 内存库代替 MySQL，所有模块共用一个数据库，但每个模块只碰自己的表。
"""
from __future__ import annotations

import sqlite3
import threading
from contextlib import contextmanager
from typing import Callable, Iterator

_conn = sqlite3.connect(":memory:", check_same_thread=False, isolation_level=None)
_conn.row_factory = sqlite3.Row
_lock = threading.RLock()                 # 同一时刻只允许一个事务（SQLite 内存库的简化做法）
_local = threading.local()


def _state():
    if not hasattr(_local, "depth"):
        _local.depth, _local.after_commit = 0, []
    return _local


@contextmanager
def transaction() -> Iterator[sqlite3.Connection]:
    """开启事务（可以嵌套：内层直接加入外层事务）。提交成功后，依次执行登记的「提交后回调」。"""
    st = _state()
    with _lock:
        outer = st.depth == 0
        if outer:
            _conn.execute("BEGIN")
            st.after_commit = []
        st.depth += 1
        try:
            yield _conn
        except BaseException:
            st.depth -= 1
            if outer:
                _conn.execute("ROLLBACK")
                st.after_commit = []
            raise
        st.depth -= 1
        if not outer:
            return
        _conn.execute("COMMIT")
        callbacks, st.after_commit = st.after_commit, []
    for cb in callbacks:                   # 锁已释放，再执行回调
        cb()


def in_transaction() -> bool:
    return _state().depth > 0


def after_commit(cb: Callable[[], None]) -> None:
    """登记一个「事务提交以后」才执行的回调（事务回滚了就不执行）"""
    _state().after_commit.append(cb)


def query(sql: str, *args) -> list[sqlite3.Row]:
    with _lock:
        return _conn.execute(sql, args).fetchall()
