"""
推荐服务（v5 新增，Python / FastAPI 版）：商品详情页下面那一栏「买了这个的人还买了」。
它是一个典型的「非核心依赖」：挂了顶多少一栏推荐，绝不能拖慢商品详情，更不能拖垮下单。
真实的推荐服务背后是模型和特征库，经常很慢；这里用一张写死的表代替，重点在上游怎么防着它。
"""
from __future__ import annotations

import time

from fastapi import FastAPI
from fastapi.responses import JSONResponse

RELATED = {1: [2, 4], 2: [1, 3], 3: [4, 1], 4: [3, 2], 5: [6, 2], 6: [5, 1]}

app = FastAPI(title="推荐服务")
_latency_ms = 0
_fail = False


@app.get("/recommendations/{product_id}")
def recommend(product_id: int):
    if _latency_ms > 0:
        time.sleep(_latency_ms / 1000)          # 模拟模型推理变慢
    if _fail:
        return JSONResponse({"error": "模拟故障：推荐服务出错"}, status_code=500)
    return {"productId": product_id, "productIds": RELATED.get(product_id, []), "servedBy": "recommendation-service"}


@app.post("/chaos")
def chaos(latencyMs: int = 0, fail: bool = False):     # noqa: N803  参数名和 Java 版保持一致
    """故障注入：只为演示，生产环境不要留这种接口"""
    global _latency_ms, _fail
    _latency_ms, _fail = latencyMs, fail
    return {"latencyMs": latencyMs, "fail": fail}
