"""
Elasticsearch 实战范例（Python / FastAPI 版）

对应正文：chapters/04-tools/05-elasticsearch.md

1. POST /setup                   建库造数据（主库 + ES），用「索引别名」指向真正的索引
2. GET  /analyze?text=...        看分词：standard 分词器 vs cjk 分词器，倒排索引里到底存了哪些词
3. GET  /search?q=...            商品搜索：全文匹配 + 品牌/价格过滤 + 排序 + 品牌聚合 + 高亮
4. GET  /compare?q=...           同一个关键词：数据库 LIKE vs ES
5. PUT  /products/{id}/price     改价格，三种同步方式：dual（双写）、dual_fail（双写但 ES 失败）、outbox（发件箱异步同步）
6. GET  /products/{id}           对比主库和 ES 里的数据是否一致
7. POST /reindex                 全量重建：从主库建一个新索引，建好后把别名原子地切过去

为了让例子只依赖一个 ES 容器，「主库」用 Python 自带的 SQLite 代替 MySQL。
同步逻辑（双写、发件箱表、按主键重新读最新数据写 ES）和用 MySQL 时完全一样。
"""
from __future__ import annotations

import os
import sqlite3
import threading
import time
from contextlib import asynccontextmanager, contextmanager
from typing import Literal

from elasticsearch import Elasticsearch, NotFoundError, helpers
from fastapi import FastAPI, HTTPException

from .data import generate

ES_URL = os.getenv("ES_URL", "http://localhost:9200")
DB_PATH = os.getenv("DB_PATH", "/tmp/es-demo-py.db")
ALIAS = os.getenv("INDEX_ALIAS", "py-products")     # 业务代码只认别名，不认真实的索引名

es = Elasticsearch(ES_URL, request_timeout=60)


@asynccontextmanager
async def lifespan(_: FastAPI):
    # 启动时开一个后台线程，负责把发件箱里的变更同步到 ES
    threading.Thread(target=outbox_worker, daemon=True).start()
    yield


app = FastAPI(title="Elasticsearch 实战范例（Python）", lifespan=lifespan)

# 索引的「表结构」：哪些字段要分词做全文搜索，哪些字段只做精确过滤、排序、聚合
INDEX_BODY = {
    "settings": {"number_of_shards": 1, "number_of_replicas": 0},
    "mappings": {
        "properties": {
            # text：会被分词，进倒排索引，用来全文搜索。cjk 分词器把中文切成两两相连的「二元组」
            "title": {"type": "text", "analyzer": "cjk"},
            # keyword：不分词，整个值当一个词，用来精确过滤、聚合、排序
            "brand": {"type": "keyword"},
            "category": {"type": "keyword"},
            "tags": {"type": "keyword"},
            "price": {"type": "double"},
            "sales": {"type": "integer"},
        }
    },
}


# ---------------------------------------------------------------------------
# 主库（SQLite，相当于 MySQL）
# ---------------------------------------------------------------------------

@contextmanager
def db():
    conn = sqlite3.connect(DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def load_product(conn, pid: int) -> dict | None:
    row = conn.execute("SELECT * FROM product WHERE id = ?", (pid,)).fetchone()
    if row is None:
        return None
    d = dict(row)
    d["tags"] = d["tags"].split(",")
    return d


def to_doc(p: dict) -> dict:
    """主库的一行 → ES 的一个文档"""
    return {k: p[k] for k in ("title", "brand", "category", "price", "sales", "tags")}


# ---------------------------------------------------------------------------
# 1. 建库造数据
# ---------------------------------------------------------------------------

def current_index() -> str | None:
    try:
        return next(iter(es.indices.get_alias(name=ALIAS)))
    except NotFoundError:
        return None


def build_index(name: str) -> int:
    """建一个新索引，把主库里所有商品批量写进去"""
    es.indices.create(index=name, **INDEX_BODY)
    with db() as conn:
        rows = [load_product(conn, r["id"]) for r in conn.execute("SELECT id FROM product")]
    actions = ({"_index": name, "_id": p["id"], "_source": to_doc(p)} for p in rows)
    ok, _ = helpers.bulk(es, actions, chunk_size=2000)
    es.indices.refresh(index=name)
    return ok


@app.post("/setup")
def setup(n: int = 20000) -> dict:
    t0 = time.perf_counter()
    with db() as conn:
        conn.executescript("""
            DROP TABLE IF EXISTS product;
            DROP TABLE IF EXISTS outbox;
            CREATE TABLE product (id INTEGER PRIMARY KEY, title TEXT, brand TEXT, category TEXT,
                                  price REAL, sales INTEGER, tags TEXT);
            -- 发件箱表：和业务数据在同一个事务里写入，记录「哪个商品需要同步到 ES」
            CREATE TABLE outbox (id INTEGER PRIMARY KEY AUTOINCREMENT, product_id INTEGER NOT NULL);
        """)
        conn.executemany(
            "INSERT INTO product VALUES (:id, :title, :brand, :category, :price, :sales, :tags)",
            [{**p, "tags": ",".join(p["tags"])} for p in generate(n)])
    # 删掉旧的索引（别名指向的那些），重新建 v1
    for name in es.indices.get(index=f"{ALIAS}_v*", ignore_unavailable=True):
        es.indices.delete(index=name)
    indexed = build_index(f"{ALIAS}_v1")
    es.indices.put_alias(index=f"{ALIAS}_v1", name=ALIAS)
    return {"products": n, "indexed": indexed, "index": f"{ALIAS}_v1", "alias": ALIAS,
            "seconds": round(time.perf_counter() - t0, 1)}


# ---------------------------------------------------------------------------
# 2. 分词
# ---------------------------------------------------------------------------

@app.get("/analyze")
def analyze(text: str = "华为无线蓝牙耳机") -> dict:
    """同一段文字，两种分词器切出来的词。倒排索引里存的就是这些词"""
    out = {}
    for analyzer in ("standard", "cjk"):
        r = es.indices.analyze(analyzer=analyzer, text=text)
        out[analyzer] = [t["token"] for t in r["tokens"]]
    return {"text": text, "tokens": out}


# ---------------------------------------------------------------------------
# 3. 商品搜索
# ---------------------------------------------------------------------------

SORTS = {
    "relevance": ["_score", {"sales": "desc"}],          # 默认：相关度优先，一样的话销量高的在前
    "sales": [{"sales": "desc"}],
    "price_asc": [{"price": "asc"}],
    "price_desc": [{"price": "desc"}],
}


@app.get("/search")
def search(q: str = "降噪耳机", brand: str | None = None, min_price: float | None = None,
           max_price: float | None = None, sort: Literal["relevance", "sales", "price_asc", "price_desc"] = "relevance",
           page: int = 1, size: int = 5) -> dict:
    # must：参与打分的全文条件；filter：只过滤、不打分（还能被缓存，更快）
    filters: list[dict] = []
    if min_price is not None or max_price is not None:
        rng = {}
        if min_price is not None:
            rng["gte"] = min_price
        if max_price is not None:
            rng["lte"] = max_price
        filters.append({"range": {"price": rng}})
    query = {"bool": {
        "must": [{"match": {"title": {"query": q, "minimum_should_match": "75%"}}}],
        "filter": filters,
    }}
    r = es.search(
        index=ALIAS, query=query, sort=SORTS[sort], from_=(page - 1) * size, size=size,
        track_total_hits=True,
        # 品牌条件放在 post_filter：先聚合、后过滤，选了「华为」之后，左侧仍然能看到其他品牌各有多少个
        post_filter={"term": {"brand": brand}} if brand else None,
        highlight={"fields": {"title": {}}, "pre_tags": ["【"], "post_tags": ["】"]},
        # 聚合：搜索结果里各品牌各有多少个，用来做页面左侧的「品牌筛选」
        aggs={"brands": {"terms": {"field": "brand", "size": 10}},
              "price_ranges": {"range": {"field": "price", "ranges": [
                  {"to": 200}, {"from": 200, "to": 1000}, {"from": 1000}]}}},
    )
    return {
        "q": q, "total": r["hits"]["total"]["value"], "tookMs": r["took"],
        "hits": [{"id": int(h["_id"]), "score": round(h["_score"], 2) if h["_score"] else None,
                  "title": h.get("highlight", {}).get("title", [h["_source"]["title"]])[0],
                  "brand": h["_source"]["brand"], "price": h["_source"]["price"], "sales": h["_source"]["sales"]}
                 for h in r["hits"]["hits"]],
        "brands": {b["key"]: b["doc_count"] for b in r["aggregations"]["brands"]["buckets"]},
        "priceRanges": {b["key"]: b["doc_count"] for b in r["aggregations"]["price_ranges"]["buckets"]},
    }


# ---------------------------------------------------------------------------
# 4. 数据库 LIKE vs ES
# ---------------------------------------------------------------------------

@app.get("/compare")
def compare(q: str = "降噪耳机") -> dict:
    t0 = time.perf_counter()
    with db() as conn:
        # LIKE '%关键词%'：必须原样连续出现，没有相关度排序，前面有 % 也用不上索引
        like_rows = conn.execute("SELECT id, title FROM product WHERE title LIKE ? LIMIT 3", (f"%{q}%",)).fetchall()
        like_total = conn.execute("SELECT COUNT(*) FROM product WHERE title LIKE ?", (f"%{q}%",)).fetchone()[0]
    like_ms = round((time.perf_counter() - t0) * 1000, 1)
    r = search(q=q, size=3)
    return {
        "q": q,
        "like": {"total": like_total, "ms": like_ms, "top": [row["title"] for row in like_rows]},
        "es": {"total": r["total"], "ms": r["tookMs"], "top": [h["title"] for h in r["hits"]]},
    }


# ---------------------------------------------------------------------------
# 5. 数据同步：双写 vs 发件箱
# ---------------------------------------------------------------------------

@app.put("/products/{pid}/price")
def update_price(pid: int, price: float, mode: Literal["dual", "dual_fail", "outbox"] = "dual") -> dict:
    if mode == "outbox":
        # 发件箱：改商品和写发件箱在同一个事务里，要么都成功要么都失败
        with db() as conn:
            n = conn.execute("UPDATE product SET price = ? WHERE id = ?", (price, pid)).rowcount
            if n == 0:
                raise HTTPException(404, "商品不存在")
            conn.execute("INSERT INTO outbox (product_id) VALUES (?)", (pid,))
        return {"id": pid, "mode": mode, "db": "已提交（并记下一条待同步）", "es": "由后台同步线程稍后写入"}

    # 双写：先写主库，提交后再写 ES。两步之间没有事务保护
    with db() as conn:
        n = conn.execute("UPDATE product SET price = ? WHERE id = ?", (price, pid)).rowcount
        if n == 0:
            raise HTTPException(404, "商品不存在")
        product = load_product(conn, pid)
    if mode == "dual_fail":
        # 模拟：主库已经提交，写 ES 时网络超时 / ES 挂了 / 进程重启
        return {"id": pid, "mode": mode, "db": "已提交", "es": "写入失败（模拟），数据不一致了"}
    es.index(index=ALIAS, id=str(pid), document=to_doc(product))
    return {"id": pid, "mode": mode, "db": "已提交", "es": "已写入"}


@app.get("/products/{pid}")
def get_product(pid: int) -> dict:
    with db() as conn:
        p = load_product(conn, pid)
        pending = conn.execute("SELECT COUNT(*) FROM outbox").fetchone()[0]
    if p is None:
        raise HTTPException(404, "商品不存在")
    doc = es.get(index=ALIAS, id=str(pid))["_source"]
    return {"id": pid, "dbPrice": p["price"], "esPrice": doc["price"], "consistent": p["price"] == doc["price"],
            "outboxPending": pending}


def outbox_worker() -> None:
    """
    后台同步线程：每 0.5 秒看一眼发件箱，把里面的商品「按主键重新读一遍最新数据」写进 ES，再删掉发件箱记录。
    用 Canal / Debezium 时，「发件箱」换成了数据库的 binlog，思路一样。
    """
    while True:
        try:
            with db() as conn:
                rows = conn.execute("SELECT id, product_id FROM outbox ORDER BY id LIMIT 500").fetchall()
                if rows:
                    ids = sorted({r["product_id"] for r in rows})
                    products = [p for p in (load_product(conn, i) for i in ids) if p]
                    # 写 ES 是幂等的：同一个商品写多少次，结果都是主库里的最新值
                    helpers.bulk(es, ({"_index": ALIAS, "_id": p["id"], "_source": to_doc(p)} for p in products))
                    conn.execute("DELETE FROM outbox WHERE id <= ?", (rows[-1]["id"],))
        except sqlite3.OperationalError:
            pass  # 还没调用 /setup，表不存在
        except Exception as e:  # 写 ES 失败：发件箱记录不删，下一轮自动重试
            print("同步失败，稍后重试：", e)
        time.sleep(0.5)




# ---------------------------------------------------------------------------
# 6. 全量重建 + 别名切换
# ---------------------------------------------------------------------------

@app.post("/reindex")
def reindex() -> dict:
    """
    改了 mapping（比如换分词器）、或者发现数据不一致时：从主库全量建一个新索引，建好后把别名原子地切过去。
    切换前搜索一直用旧索引，切换后立刻用新索引，用户无感知。
    """
    t0 = time.perf_counter()
    old = current_index()
    version = int(old.rsplit("_v", 1)[1]) + 1 if old else 1
    new = f"{ALIAS}_v{version}"
    count = build_index(new)
    actions = [{"add": {"index": new, "alias": ALIAS}}]
    if old:
        actions.insert(0, {"remove": {"index": old, "alias": ALIAS}})
    es.indices.update_aliases(actions=actions)   # 一个请求里「删旧加新」，原子操作
    if old:
        es.indices.delete(index=old)
    return {"old": old, "new": new, "indexed": count, "seconds": round(time.perf_counter() - t0, 1)}
