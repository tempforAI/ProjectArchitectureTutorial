"""
MySQL 与 PostgreSQL 实战范例（Python / FastAPI 版）

对应正文：chapters/04-tools/04-mysql-postgresql.md

每个接口路径的第一段是数据库：/mysql/... 或 /pg/...，同一个实验在两个数据库上各跑一遍，方便对比。
1. POST /{db}/setup        建表、造数据（订单 30 万行、商品属性 5 万行）
2. GET  /{db}/index-demo   同一条查询，加索引前后的执行计划和耗时
3. GET  /{db}/isolation    事务隔离级别：读已提交 vs 可重复读，以及两个数据库在并发更新时的不同表现
4. POST /{db}/stock-demo   200 人同时抢 100 件库存：朴素写法 / 悲观锁 / 乐观锁 / 条件更新
5. GET  /{db}/json-demo    JSON 查询：MySQL 的 JSON + 生成列 / 多值索引 vs PostgreSQL 的 JSONB + GIN 索引
"""
from __future__ import annotations

import os
import queue
import re
import time
from concurrent.futures import ThreadPoolExecutor
from typing import Literal

import psycopg
import pymysql
from fastapi import FastAPI, HTTPException

from . import sql

DB = Literal["mysql", "pg"]

MYSQL = dict(host=os.getenv("MYSQL_HOST", "localhost"), port=int(os.getenv("MYSQL_PORT", "3306")),
             user=os.getenv("MYSQL_USER", "shop"), password=os.getenv("MYSQL_PASSWORD", "shop"),
             database=os.getenv("MYSQL_DB", "shop"))
PG_DSN = os.getenv("PG_DSN", "host=localhost port=5432 user=shop password=shop dbname=shop")

app = FastAPI(title="MySQL 与 PostgreSQL 实战范例（Python）")


# ---------------------------------------------------------------------------
# 连接：两个驱动的用法几乎一样（cursor.execute / fetchall / rowcount，占位符都是 %s）
# ---------------------------------------------------------------------------

def connect(db: str):
    if db == "mysql":
        return pymysql.connect(**MYSQL, autocommit=True, charset="utf8mb4")
    # ClientCursor：在客户端把参数拼进 SQL，和 PyMySQL 行为一致（EXPLAIN 带参数时也能用）
    return psycopg.connect(PG_DSN, autocommit=True, cursor_factory=psycopg.ClientCursor)


def run(conn, statement: str, params: tuple | None = None):
    # params 为 None 时驱动不会解析 SQL 里的 %，所以 n % 4 这种取模写法可以原样执行
    with conn.cursor() as cur:
        cur.execute(statement, params)
        rows = cur.fetchall() if cur.description else []
        return rows, cur.rowcount


def stock_of(conn) -> int:
    return run(conn, "SELECT stock FROM product WHERE id = 1")[0][0][0]


def check_db(db: str) -> None:
    if db not in ("mysql", "pg"):
        raise HTTPException(404, "db 只能是 mysql 或 pg")


# ---------------------------------------------------------------------------
# 1. 建表、造数据
# ---------------------------------------------------------------------------

@app.post("/{db}/setup")
def setup(db: DB) -> dict:
    t0 = time.perf_counter()
    with connect(db) as conn:
        for s in (sql.MYSQL_SETUP if db == "mysql" else sql.PG_SETUP):
            run(conn, s)
        orders = run(conn, "SELECT COUNT(*) FROM orders")[0][0][0]
        docs = run(conn, "SELECT COUNT(*) FROM product_doc")[0][0][0]
    return {"db": db, "orders": orders, "productDocs": docs, "seconds": round(time.perf_counter() - t0, 1)}


# ---------------------------------------------------------------------------
# 2. 索引与执行计划
# ---------------------------------------------------------------------------

def clean_plan(rows) -> list[str]:
    """把执行计划里的 cost 数字去掉，只留下「怎么查」的关键信息，方便阅读"""
    text = "\n".join(r[0] for r in rows)
    text = re.sub(r"\s*\(cost=[^)]*\)", "", text)
    text = re.sub(r"\s*\(actual[^)]*\)", "", text)
    return [ln.rstrip() for ln in text.splitlines() if ln.strip()]


def timed(conn, statement: str, params: tuple, times: int = 20) -> float:
    """同一条查询跑 times 次，取平均毫秒数"""
    t0 = time.perf_counter()
    for _ in range(times):
        run(conn, statement, params)
    return round((time.perf_counter() - t0) * 1000 / times, 2)


@app.get("/{db}/index-demo")
def index_demo(db: DB) -> dict:
    q, params = sql.ORDER_QUERY[db], (42, "PAID")
    with connect(db) as conn:
        try:
            run(conn, sql.DROP_INDEX[db])      # 先确保没有索引
        except Exception:
            pass
        before = {"plan": clean_plan(run(conn, sql.EXPLAIN[db] + q, params)[0]), "avgMs": timed(conn, q, params)}
        run(conn, sql.CREATE_INDEX)            # 建联合索引 (user_id, status, created_at)
        run(conn, sql.ANALYZE[db])             # 更新统计信息，让优化器知道新索引
        after = {"plan": clean_plan(run(conn, sql.EXPLAIN[db] + q, params)[0]), "avgMs": timed(conn, q, params)}
        rows = len(run(conn, q, params)[0])
    return {"db": db, "query": q.replace("%s", "{}").format(*[repr(p) for p in params]), "rows": rows, "before": before, "after": after,
            "speedup": round(before["avgMs"] / max(after["avgMs"], 0.01), 1)}


# ---------------------------------------------------------------------------
# 3. 事务隔离级别
# ---------------------------------------------------------------------------

@app.get("/{db}/isolation")
def isolation(db: DB, level: Literal["READ COMMITTED", "REPEATABLE READ"] = "READ COMMITTED") -> dict:
    """
    事务 A 在读库存的过程中，事务 B 改了库存并提交。看 A 前后两次读到的值，以及 A 再去改库存会怎样。
    """
    steps: list[str] = []
    with connect(db) as admin:
        run(admin, "UPDATE product SET stock = 100, version = 0 WHERE id = 1")
    a, b = connect(db), connect(db)
    try:
        if db == "mysql":
            run(a, f"SET SESSION TRANSACTION ISOLATION LEVEL {level}")
            run(a, "START TRANSACTION")
        else:
            run(a, f"BEGIN ISOLATION LEVEL {level}")
        steps.append(f"A 开启事务（{level}），第一次读库存：{stock_of(a)}")

        run(b, "UPDATE product SET stock = stock - 10 WHERE id = 1")   # B 自动提交
        steps.append("B 把库存减 10 并提交")

        steps.append(f"A 第二次读库存：{stock_of(a)}")
        try:
            run(a, "UPDATE product SET stock = stock - 1 WHERE id = 1")
            steps.append(f"A 执行 UPDATE stock = stock - 1：成功，A 再读库存：{stock_of(a)}")
            run(a, "COMMIT")
            steps.append("A 提交")
        except Exception as e:
            steps.append(f"A 执行 UPDATE stock = stock - 1：失败，{str(e).splitlines()[0]}")
            run(a, "ROLLBACK")
            steps.append("A 回滚（业务代码应该捕获这个错误并重试整个事务）")
        steps.append(f"最终库存：{stock_of(b)}")
    finally:
        a.close()
        b.close()
    return {"db": db, "level": level, "steps": steps}


# ---------------------------------------------------------------------------
# 4. 并发扣库存：200 个人同时抢 100 件
# ---------------------------------------------------------------------------

THINK_SECONDS = 0.002   # 模拟「读到库存之后、写回之前」的业务处理时间（算优惠、校验等），让并发问题更容易出现


def buy_naive(conn) -> tuple[str, int]:
    """朴素写法：先查再改，改的时候直接写「我算出来的新值」。两个人同时读到 50，都写回 49，丢了一次扣减"""
    stock = stock_of(conn)
    if stock <= 0:
        return "sold_out", 0
    time.sleep(THINK_SECONDS)
    run(conn, "UPDATE product SET stock = %s WHERE id = 1", (stock - 1,))
    return "sold", 0


def buy_pessimistic(conn, db: str) -> tuple[str, int]:
    """悲观锁：SELECT ... FOR UPDATE 把这一行锁住，别人要等我提交才能读写它"""
    run(conn, "START TRANSACTION" if db == "mysql" else "BEGIN")
    try:
        stock = run(conn, "SELECT stock FROM product WHERE id = 1 FOR UPDATE")[0][0][0]
        if stock <= 0:
            run(conn, "COMMIT")
            return "sold_out", 0
        time.sleep(THINK_SECONDS)
        run(conn, "UPDATE product SET stock = stock - 1 WHERE id = 1")
        run(conn, "COMMIT")
        return "sold", 0
    except Exception:
        run(conn, "ROLLBACK")
        raise


def buy_optimistic(conn) -> tuple[str, int]:
    """乐观锁：不加锁，更新时带上「我读到的版本号」，版本号变了说明有人抢先改过，重试"""
    retries = 0
    while retries < 200:
        rows = run(conn, "SELECT stock, version FROM product WHERE id = 1")[0]
        stock, version = rows[0]
        if stock <= 0:
            return "sold_out", retries
        time.sleep(THINK_SECONDS)
        _, n = run(conn, "UPDATE product SET stock = stock - 1, version = version + 1 "
                         "WHERE id = 1 AND version = %s", (version,))
        if n == 1:
            return "sold", retries
        retries += 1          # 0 行被更新：版本号已经变了，重新读一遍再试
    return "gave_up", retries


def buy_atomic(conn) -> tuple[str, int]:
    """条件更新：一条 SQL 搞定，「库存大于 0」的判断和扣减在数据库里原子地完成"""
    _, n = run(conn, "UPDATE product SET stock = stock - 1 WHERE id = 1 AND stock > 0")
    return ("sold" if n == 1 else "sold_out"), 0


@app.post("/{db}/stock-demo")
def stock_demo(db: DB, mode: Literal["naive", "pessimistic", "optimistic", "atomic"] = "naive",
               buyers: int = 200) -> dict:
    with connect(db) as admin:
        run(admin, "UPDATE product SET stock = 100, version = 0 WHERE id = 1")
    workers = 20
    pool: queue.Queue = queue.Queue()        # 一个最简单的连接池：20 个线程，20 条连接
    for _ in range(workers):
        pool.put(connect(db))

    def one_buyer(_: int) -> tuple[str, int]:
        conn = pool.get()
        try:
            if mode == "naive":
                return buy_naive(conn)
            if mode == "pessimistic":
                return buy_pessimistic(conn, db)
            if mode == "optimistic":
                return buy_optimistic(conn)
            return buy_atomic(conn)
        finally:
            pool.put(conn)

    t0 = time.perf_counter()
    with ThreadPoolExecutor(workers) as ex:
        results = list(ex.map(one_buyer, range(buyers)))
    ms = round((time.perf_counter() - t0) * 1000)
    while not pool.empty():
        pool.get().close()

    sold = sum(1 for r, _ in results if r == "sold")
    with connect(db) as admin:
        final = stock_of(admin)
    return {"db": db, "mode": mode, "buyers": buyers, "sold": sold,
            "soldOut": sum(1 for r, _ in results if r == "sold_out"),
            "retries": sum(n for _, n in results), "finalStock": final,
            # 卖出件数 + 剩余库存 应该正好等于 100，否则就是超卖或者少扣
            "correct": sold + final == 100 and final >= 0, "ms": ms}


# ---------------------------------------------------------------------------
# 5. JSON 查询
# ---------------------------------------------------------------------------

@app.get("/{db}/json-demo")
def json_demo(db: DB) -> dict:
    q = sql.JSON_QUERY[db]
    with connect(db) as conn:
        for s in sql.JSON_DROP[db]:
            try:
                run(conn, s)
            except Exception:
                pass
        before = {"plan": clean_plan(run(conn, sql.EXPLAIN[db] + q)[0]), "avgMs": timed(conn, q, None)}
        for s in sql.JSON_INDEX[db]:
            run(conn, s)
        run(conn, "ANALYZE TABLE product_doc" if db == "mysql" else "ANALYZE product_doc")
        after = {"plan": clean_plan(run(conn, sql.EXPLAIN[db] + q)[0]), "avgMs": timed(conn, q, None)}
        count = run(conn, q)[0][0][0]
    return {"db": db, "query": q, "count": count, "indexes": sql.JSON_INDEX[db], "before": before, "after": after}
