"""
MongoDB 实战范例（Python / FastAPI 版）

对应正文：chapters/04-tools/06-mongodb.md

场景：商品详情和评论。手机、T 恤、图书的属性和 SKU 结构完全不同，评论很多而且一直在增长。
1. POST /setup                      建集合、建索引、加校验规则，写入 3000 个商品和约 3 万条评论
2. GET  /products/{id}              一次查询拿到完整的商品详情（属性、SKU、评分汇总、最新 3 条评论）
3. GET  /search?category=&attr=&max_price=   按「任意属性」筛选商品，看执行计划有没有用上索引
4. POST /products/{id}/reviews      发表评论：在一个事务里写评论 + 更新商品的评分汇总（fail=true 演示回滚）
5. GET  /products/{id}/reviews      评论分页（评论单独一个集合，不塞进商品文档）
6. GET  /stats/stars/{id}           聚合：某个商品各星级的评论数
7. GET  /stats/categories           聚合：每个品类的商品数、价格区间、总库存
8. POST /products                   新增一个全新品类的商品，不用改表结构；校验规则拦住缺字段的数据
"""
from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi import Body, FastAPI, HTTPException
from pymongo import ASCENDING, DESCENDING, MongoClient
from pymongo.errors import DuplicateKeyError, WriteError

from .data import generate

MONGO_URL = os.getenv("MONGO_URL", "mongodb://localhost:27017/?directConnection=true")
DB_NAME = os.getenv("MONGO_DB", "shop_py")
BASE_TIME = datetime(2026, 1, 1, tzinfo=timezone.utc)

client = MongoClient(MONGO_URL, tz_aware=True)
db = client[DB_NAME]
app = FastAPI(title="MongoDB 实战范例（Python）")

# 校验规则：MongoDB 不强制表结构，但可以给集合加 JSON Schema 校验，至少保证关键字段存在、类型正确
PRODUCT_SCHEMA = {
    "$jsonSchema": {
        "bsonType": "object",
        "required": ["name", "category", "skus"],
        "properties": {
            "name": {"bsonType": "string"},
            "category": {"bsonType": "string"},
            "skus": {
                "bsonType": "array", "minItems": 1,
                "items": {"bsonType": "object", "required": ["skuId", "price"],
                          "properties": {"price": {"bsonType": ["int", "long", "double", "decimal"], "minimum": 0}}},
            },
        },
    }
}


def review_summary(r: dict) -> dict:
    """商品文档里只冗余评论的摘要，完整评论在 reviews 集合里"""
    return {"user": r["user"], "stars": r["stars"], "text": r["text"], "createdAt": r["createdAt"]}


# ---------------------------------------------------------------------------
# 1. 建集合、建索引、造数据
# ---------------------------------------------------------------------------

@app.post("/setup")
def setup(products: int = 3000, reviews_per_product: int = 10) -> dict:
    db.drop_collection("products")
    db.drop_collection("reviews")
    db.create_collection("products", validator=PRODUCT_SCHEMA)
    items, reviews = generate(products, reviews_per_product)
    for r in reviews:
        r["createdAt"] = BASE_TIME + timedelta(minutes=r.pop("seq"))

    # 「计算模式」：评分的数量、总和、平均分提前算好存在商品里，读详情时不用再去数评论
    # 「子集模式」：只把最新 3 条评论嵌进商品文档，完整评论在单独的集合里分页查
    by_product: dict[int, list[dict]] = {}
    for r in reviews:
        by_product.setdefault(r["productId"], []).append(r)
    for p in items:
        rs = by_product.get(p["_id"], [])
        total = sum(r["stars"] for r in rs)
        p["rating"] = {"count": len(rs), "sum": total, "avg": 0}
        p["latestReviews"] = [review_summary(r) for r in sorted(rs, key=lambda r: r["createdAt"], reverse=True)[:3]]

    db.products.insert_many(items)
    db.reviews.insert_many(reviews)
    # 平均分交给数据库算（和发表评论时的算法一样），保证 Java 版、Python 版结果一致
    db.products.update_many({"rating.count": {"$gt": 0}}, [
        {"$set": {"rating.avg": {"$round": [{"$divide": ["$rating.sum", "$rating.count"]}, 2]}}}])

    # 「属性模式」：所有属性统一存成 [{k, v}]，一个复合索引就能支持按任意属性筛选
    db.products.create_index([("category", ASCENDING), ("attrs.k", ASCENDING), ("attrs.v", ASCENDING)],
                             name="category_attrs")
    db.products.create_index([("skus.price", ASCENDING)], name="sku_price")
    db.reviews.create_index([("productId", ASCENDING), ("createdAt", DESCENDING)], name="product_time")
    return {"products": db.products.count_documents({}), "reviews": db.reviews.count_documents({}),
            "indexes": {"products": sorted(db.products.index_information()),
                        "reviews": sorted(db.reviews.index_information())}}


# ---------------------------------------------------------------------------
# 2. 商品详情：一次查询
# ---------------------------------------------------------------------------

@app.get("/products/{pid}")
def get_product(pid: int) -> dict:
    p = db.products.find_one({"_id": pid})
    if p is None:
        raise HTTPException(404, "商品不存在")
    return p


# ---------------------------------------------------------------------------
# 3. 按任意属性筛选 + 看执行计划
# ---------------------------------------------------------------------------

def plan_stages(plan: dict) -> list[str]:
    """把执行计划树压平成 ["FETCH", "IXSCAN category_attrs"] 这样的列表，方便阅读"""
    out = []
    while plan:
        stage = plan["stage"]
        out.append(f"{stage} {plan['indexName']}" if "indexName" in plan else stage)
        plan = plan.get("inputStage")
    return out


@app.get("/search")
def search(category: str = "手机", attr: str = "芯片:麒麟 9010", max_price: int | None = 3000,
           limit: int = 5) -> dict:
    k, v = attr.split(":", 1)
    flt: dict[str, Any] = {"category": category,
                           # $elemMatch：同一个数组元素要同时满足 k 和 v，否则「芯片=小米」这种错配也会被匹配上
                           "attrs": {"$elemMatch": {"k": k, "v": v}}}
    if max_price is not None:
        flt["skus.price"] = {"$lte": max_price}       # 只要有一个 SKU 的价格不超过 max_price

    def explain(hint: dict | None = None) -> dict:
        cmd = {"find": "products", "filter": flt}
        if hint:
            cmd["hint"] = hint
        e = db.command("explain", cmd, verbosity="executionStats")
        return {"plan": plan_stages(e["queryPlanner"]["winningPlan"]),
                "docsExamined": e["executionStats"]["totalDocsExamined"],
                "ms": e["executionStats"]["executionTimeMillis"]}

    docs = list(db.products.find(flt, {"name": 1, "skus.price": 1}).sort("_id", 1).limit(limit))
    return {
        "filter": flt,
        "count": db.products.count_documents(flt),
        "withIndex": explain(),
        "withoutIndex": explain({"$natural": 1}),     # 强制不用索引：全集合扫描
        "sample": [{"id": d["_id"], "name": d["name"], "minPrice": min(s["price"] for s in d["skus"])} for d in docs],
    }


# ---------------------------------------------------------------------------
# 4. 发表评论：多文档事务
# ---------------------------------------------------------------------------

def rating_pipeline(review: dict) -> list[dict]:
    """用「管道更新」一次算好：数量 +1、总分 + stars、最新评论放最前面只留 3 条，再重新算平均分"""
    return [
        {"$set": {"rating.count": {"$add": ["$rating.count", 1]},
                  "rating.sum": {"$add": ["$rating.sum", review["stars"]]},
                  "latestReviews": {"$slice": [{"$concatArrays": [[review_summary(review)], "$latestReviews"]}, 3]}}},
        {"$set": {"rating.avg": {"$round": [{"$divide": ["$rating.sum", "$rating.count"]}, 2]}}},
    ]


@app.post("/products/{pid}/reviews")
def add_review(pid: int, body: dict = Body(...), fail: bool = False) -> dict:
    review = {"productId": pid, "user": body["user"], "stars": int(body["stars"]), "text": body["text"],
              "createdAt": datetime.now(timezone.utc)}

    def work(session):
        db.reviews.insert_one(review, session=session)
        # 管道更新：数量 +1、总分 + stars、重算平均分、最新评论只留 3 条
        res = db.products.update_one({"_id": pid}, rating_pipeline(review), session=session)
        if res.matched_count == 0:
            raise HTTPException(404, "商品不存在")
        if fail:
            raise RuntimeError("模拟：写完评论、更新完汇总后，程序出错了")

    # 事务需要副本集（单节点也可以配成只有一个成员的副本集，docker-compose.yml 里就是这么做的）
    with client.start_session() as session:
        try:
            session.with_transaction(work)
        except RuntimeError as e:
            p = db.products.find_one({"_id": pid}, {"rating": 1})
            return {"committed": False, "error": str(e), "rating": p["rating"],
                    "reviewsInDb": db.reviews.count_documents({"productId": pid})}
    p = db.products.find_one({"_id": pid}, {"rating": 1, "latestReviews": 1})
    return {"committed": True, "rating": p["rating"], "latestReviews": p["latestReviews"],
            "reviewsInDb": db.reviews.count_documents({"productId": pid})}


@app.get("/products/{pid}/reviews")
def list_reviews(pid: int, page: int = 1, size: int = 5) -> dict:
    cur = (db.reviews.find({"productId": pid}, {"_id": 0}).sort("createdAt", DESCENDING)
           .skip((page - 1) * size).limit(size))
    return {"productId": pid, "total": db.reviews.count_documents({"productId": pid}), "page": page,
            "items": list(cur)}


# ---------------------------------------------------------------------------
# 5. 聚合
# ---------------------------------------------------------------------------

@app.get("/stats/stars/{pid}")
def stars(pid: int) -> dict:
    rows = db.reviews.aggregate([
        {"$match": {"productId": pid}},
        {"$group": {"_id": "$stars", "count": {"$sum": 1}}},
        {"$sort": {"_id": -1}},
    ])
    return {"productId": pid, "stars": {f"{r['_id']}星": r["count"] for r in rows}}


@app.get("/stats/categories")
def categories() -> list[dict]:
    return list(db.products.aggregate([
        {"$unwind": "$skus"},                                   # 每个 SKU 展开成一行
        {"$group": {"_id": "$category",
                    "products": {"$addToSet": "$_id"},
                    "skus": {"$sum": 1},
                    "minPrice": {"$min": "$skus.price"},
                    "maxPrice": {"$max": "$skus.price"},
                    "stock": {"$sum": "$skus.stock"}}},
        {"$project": {"_id": 0, "category": "$_id", "products": {"$size": "$products"}, "skus": 1,
                      "minPrice": 1, "maxPrice": 1, "stock": 1}},
        {"$sort": {"category": 1}},
    ]))


# ---------------------------------------------------------------------------
# 6. 新品类：不用改表结构
# ---------------------------------------------------------------------------

@app.post("/products")
def create_product(doc: dict = Body(...)) -> dict:
    doc.setdefault("rating", {"count": 0, "sum": 0, "avg": 0})
    doc.setdefault("latestReviews", [])
    try:
        db.products.insert_one(doc)
    except DuplicateKeyError:        # 注意先捕获它：DuplicateKeyError 是 WriteError 的子类
        raise HTTPException(409, "商品 ID 已存在")
    except WriteError as e:          # 校验规则不通过
        raise HTTPException(400, f"文档校验失败（缺少必填字段或类型不对）：{e.details.get('errmsg', str(e))}")
    return {"inserted": doc["_id"], "category": doc.get("category")}
