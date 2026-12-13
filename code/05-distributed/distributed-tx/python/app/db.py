"""
四个「服务」各自的数据库。

真实系统里它们是四个独立部署的服务、四个独立的 MySQL；为了一条命令就能跑起来，
这里放在同一个进程里，但**每个服务一个独立的 SQLite 内存数据库连接**：
一个连接上的事务管不到另一个连接，和「跨库没法用一个本地事务」是一模一样的处境。

FastAPI 的 async 接口和后台任务都跑在同一个事件循环线程里，
两次 await 之间的同步代码不会被打断，所以 BEGIN ... COMMIT 之间不 await，就是一个完整的事务。
"""
from __future__ import annotations

import sqlite3

INITIAL_STOCK = 10          # 商品 100 的初始库存
INITIAL_BALANCE = 1000      # 用户 1 的初始余额（元）


def _connect() -> sqlite3.Connection:
    conn = sqlite3.connect(":memory:", check_same_thread=False, isolation_level=None)   # 事务手动控制
    conn.row_factory = sqlite3.Row
    return conn


# 订单服务的库：订单、本地消息表（outbox）、Saga 执行日志
order_db = _connect()
# 库存服务的库
inventory_db = _connect()
# 账户服务的库
account_db = _connect()
# 积分服务的库：积分、消费记录（去重，5.3 讲过）
points_db = _connect()

ORDER_SCHEMA = """
CREATE TABLE orders (
    id       INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id  INTEGER NOT NULL,
    amount   INTEGER NOT NULL,
    status   VARCHAR(16) NOT NULL,        -- CREATED / PENDING / CONFIRMED / CANCELLED
    kind     VARCHAR(16) NOT NULL,        -- naive / outbox / saga，方便区分是哪个演示建的
    saga_id  VARCHAR(64) UNIQUE           -- Saga 演示用：一个 Saga 只建一个订单
);
-- 本地消息表：和订单在同一个库，所以能和订单放进同一个本地事务
CREATE TABLE outbox (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,   -- 投递时按 id 顺序发
    event_id   VARCHAR(64) NOT NULL UNIQUE,         -- 消息唯一 id，下游拿它去重
    topic      VARCHAR(64) NOT NULL,
    payload    TEXT NOT NULL,
    status     VARCHAR(8) NOT NULL DEFAULT 'NEW',   -- NEW 待投递 / SENT 已投递
    retries    INTEGER NOT NULL DEFAULT 0
);
-- Saga 执行日志：每一步做了什么、结果如何，出了问题能查、能恢复
CREATE TABLE saga_log (
    id       INTEGER PRIMARY KEY AUTOINCREMENT,
    saga_id  VARCHAR(64) NOT NULL,
    step     VARCHAR(32) NOT NULL,
    action   VARCHAR(16) NOT NULL,        -- EXECUTE / COMPENSATE
    result   VARCHAR(16) NOT NULL,        -- OK / FAILED / SKIPPED
    detail   TEXT
);
"""

INVENTORY_SCHEMA = """
CREATE TABLE stock (product_id INTEGER PRIMARY KEY, available INTEGER NOT NULL);
-- 库存流水：saga_id 唯一，扣减和回补都靠它做幂等（5.3 的「流水表 + 唯一索引」）
CREATE TABLE stock_log (
    saga_id    VARCHAR(64) NOT NULL,
    type       VARCHAR(8) NOT NULL,       -- DEDUCT / RETURN
    product_id INTEGER NOT NULL,
    quantity   INTEGER NOT NULL,
    PRIMARY KEY (saga_id, type)
);
"""

ACCOUNT_SCHEMA = """
CREATE TABLE account (user_id INTEGER PRIMARY KEY, balance INTEGER NOT NULL);
CREATE TABLE account_log (
    saga_id  VARCHAR(64) NOT NULL,
    type     VARCHAR(8) NOT NULL,         -- PAY / REFUND
    user_id  INTEGER NOT NULL,
    amount   INTEGER NOT NULL,
    PRIMARY KEY (saga_id, type)
);
"""

POINTS_SCHEMA = """
CREATE TABLE user_points (user_id INTEGER PRIMARY KEY, points INTEGER NOT NULL);
CREATE TABLE consumed_message (message_id VARCHAR(64) PRIMARY KEY);
"""


def init_all() -> None:
    for conn, schema in ((order_db, ORDER_SCHEMA), (inventory_db, INVENTORY_SCHEMA),
                         (account_db, ACCOUNT_SCHEMA), (points_db, POINTS_SCHEMA)):
        tables = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table' "
                                             "AND name NOT LIKE 'sqlite_%'")]
        for t in tables:
            conn.execute(f"DROP TABLE {t}")
        conn.executescript(schema)
    inventory_db.execute("INSERT INTO stock VALUES (100, ?)", (INITIAL_STOCK,))
    account_db.execute("INSERT INTO account VALUES (1, ?)", (INITIAL_BALANCE,))


def one(conn: sqlite3.Connection, sql: str, *args):
    row = conn.execute(sql, args).fetchone()
    return None if row is None else row[0]
