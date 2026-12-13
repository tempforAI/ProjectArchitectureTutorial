"""
注册中心与配置中心范例（Python / FastAPI 版）：库存服务 inventory-service

对应正文：chapters/04-tools/08-nacos-consul.md

和 Java 版完全对等，而且会注册到 Consul 的「同一个服务名」下：
Java 实例和 Python 实例混在一起，调用方根本不在乎对方是什么语言写的。

这个程序同时扮演两个角色：
1. 服务提供者：启动时注册到 Consul，提供 /stock/{sku}；Consul 每 5 秒访问一次 /health 做体检。
2. 服务调用者：/call/stock/{sku} 先问 Consul「inventory-service 有哪些健康实例」，再轮询挑一个调用。

配置 inventory.* 来自 Consul KV（config/inventory-service/data），后台任务用「阻塞查询」监听，变了立刻生效。
"""
from __future__ import annotations

import asyncio
import itertools
import logging
import os
from contextlib import asynccontextmanager

import httpx
import yaml
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import JSONResponse

from .consul_client import Consul

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("inventory")
logging.getLogger("httpx").setLevel(logging.WARNING)

SERVICE_NAME = "inventory-service"
PORT = int(os.getenv("PORT", "8090"))
SERVICE_HOST = os.getenv("SERVICE_HOST", "localhost")         # 别人通过什么地址找到我
SERVICE_PORT = int(os.getenv("SERVICE_PORT", str(PORT)))
INSTANCE_ID = os.getenv("INSTANCE_ID", f"inventory-python-{SERVICE_PORT}")
CONFIG_KEY = f"config/{SERVICE_NAME}/data"                    # 和 Spring Cloud Consul 的默认规则一样

consul = Consul(os.getenv("CONSUL_URL", "http://localhost:8500"))

# ---------------------------------------------------------------------------
# 配置：先有一份本地默认值，Consul 里有配置就覆盖它
# ---------------------------------------------------------------------------
DEFAULTS = {"low-stock-threshold": 10, "flash-sale-enabled": False, "banner": "日常价"}
config: dict = dict(DEFAULTS)


def apply_config(text: str | None) -> None:
    global config
    remote = (yaml.safe_load(text) or {}).get("inventory", {}) if text else {}
    new = {**DEFAULTS, **remote}
    if new != config:
        log.info("配置已刷新：%s -> %s", config, new)
    config = new          # 整体替换成一个新字典，读的人不会看到「改了一半」的配置


async def watch_config() -> None:
    """后台任务：用阻塞查询监听配置。没变化时请求会挂在 Consul 那里最多 30 秒，一变化立刻返回。"""
    index = 0
    while True:
        try:
            text, new_index = await consul.get_kv(CONFIG_KEY, index=index)
            if new_index != index:
                apply_config(text)
            # 版本号变小说明 Consul 重置过，从头再来（Consul 官方文档建议的处理方式）
            index = new_index if new_index >= index else 0
        except (httpx.HTTPError, yaml.YAMLError) as e:
            log.warning("读取配置失败，5 秒后重试：%r", e)
            await asyncio.sleep(5)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # 启动：先同步读一次配置，再注册自己，再开始监听配置变化
    try:
        text, _ = await consul.get_kv(CONFIG_KEY)
        apply_config(text)
        await consul.register(SERVICE_NAME, INSTANCE_ID, SERVICE_HOST, SERVICE_PORT, "/health", {"lang": "python"})
        log.info("已注册到 Consul：%s -> %s:%s", INSTANCE_ID, SERVICE_HOST, SERVICE_PORT)
    except httpx.HTTPError as e:
        log.warning("连不上 Consul，先用本地默认配置启动：%r", e)
    watcher = asyncio.create_task(watch_config())
    yield
    # 关闭：主动注销，调用方立刻就不会再把请求发给我（不用等健康检查超时）
    watcher.cancel()
    await consul.deregister(INSTANCE_ID)
    log.info("已从 Consul 注销：%s", INSTANCE_ID)


app = FastAPI(title="库存服务（Python）", lifespan=lifespan)
healthy = True
STOCK = {"sku-1": 120, "sku-2": 8, "sku-3": 0}


@app.get("/health")
def health():
    """Consul 的体检接口：返回 200 是健康，返回 503 就是不健康"""
    if healthy:
        return {"status": "UP"}
    return JSONResponse({"status": "DOWN", "reason": "手动设置为不健康（演示用）"}, status_code=503)


# ---------------- 1. 作为「服务提供者」 ----------------

@app.get("/stock/{sku}")
def stock(sku: str):
    n = STOCK.get(sku, 0)
    c = config            # 先拿到当前这份配置的引用，整个请求都用它
    return {"sku": sku, "stock": n,
            "low_stock": n < c["low-stock-threshold"],     # 阈值来自配置中心
            "flash_sale": c["flash-sale-enabled"],          # 开关来自配置中心
            "banner": c["banner"], "instance": INSTANCE_ID}


@app.get("/config")
def current_config():
    return {"low_stock_threshold": config["low-stock-threshold"],
            "flash_sale_enabled": config["flash-sale-enabled"],
            "banner": config["banner"], "instance": INSTANCE_ID}


@app.post("/admin/health")
def set_health(status: str = Query(..., pattern="^(up|down)$")):
    global healthy
    healthy = status == "up"
    return {"instance": INSTANCE_ID, "healthy": healthy}


# ---------------- 2. 作为「服务调用者」 ----------------

@app.get("/discovery/{service}")
async def discover(service: str):
    return [{"id": i["id"], "address": f'{i["host"]}:{i["port"]}', "lang": i["lang"]}
            for i in await consul.healthy_instances(service)]


rr = itertools.count()            # 轮询计数器
caller = httpx.AsyncClient(timeout=3.0)


@app.get("/call/stock/{sku}")
async def call_stock(sku: str):
    instances = await consul.healthy_instances(SERVICE_NAME)    # ① 问注册中心：现在谁是健康的
    if not instances:
        raise HTTPException(503, "inventory-service 没有健康的实例")
    inst = instances[next(rr) % len(instances)]                 # ② 轮询挑一个
    resp = await caller.get(f'http://{inst["host"]}:{inst["port"]}/stock/{sku}')   # ③ 调用
    return {"caller": INSTANCE_ID, "response": resp.json()}
