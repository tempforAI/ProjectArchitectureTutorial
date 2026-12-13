"""
库存系统（老 ERP）：只认 XML。一个地址 POST /erp，根元素的名字决定做什么操作，
出错时返回 <fault>，这是模仿老式 SOAP 服务的风格。它不知道总线、也不知道订单系统的存在。
"""
import asyncio
import os
import threading

from fastapi import FastAPI, Request
from fastapi.responses import Response

from .xmlmsg import from_xml, to_xml

DELAY = int(os.environ.get("ERP_DELAY_MS", "200")) / 1000    # 老系统比较慢：每次调用 200 毫秒
PRODUCTS = {1: ("机械键盘", 299), 2: ("无线鼠标", 99), 3: ("显示器", 1299)}
INITIAL = {1: 10, 2: 5, 3: 2}
stock = dict(INITIAL)
lock = threading.Lock()

app = FastAPI(title="ERP 库存系统（XML）")


def xml(body: str, status: int = 200) -> Response:
    return Response(body, status_code=status, media_type="application/xml")


def fault(code: str, message: str) -> Response:
    return xml(to_xml("fault", {"code": code, "message": message}), 500)


@app.post("/erp")
async def erp(request: Request):
    op, data = from_xml((await request.body()).decode())
    await asyncio.sleep(DELAY)      # 模拟老系统的处理时间（用 asyncio.sleep，不阻塞其他请求）
    pid = data.get("productId")
    if pid not in PRODUCTS:
        return fault("NOT_FOUND", f"商品不存在：{pid}")
    name, price = PRODUCTS[pid]
    with lock:
        if op == "getProduct":
            return xml(to_xml("product", {"productId": pid, "name": name, "price": price, "stock": stock[pid]}))
        if op == "reserve":
            qty = data["quantity"]
            if stock[pid] < qty:
                return xml(to_xml("reserveResult", {"ok": False, "left": stock[pid]}))
            stock[pid] -= qty
            return xml(to_xml("reserveResult", {"ok": True, "left": stock[pid]}))
        if op == "release":                    # 补偿：把扣掉的库存还回去
            stock[pid] += data["quantity"]
            return xml(to_xml("releaseResult", {"ok": True, "left": stock[pid]}))
    return fault("UNKNOWN_OPERATION", f"不支持的操作：{op}")


@app.post("/admin/reset")
def reset():
    with lock:
        stock.clear()
        stock.update(INITIAL)
    return {"message": "库存已重置"}
