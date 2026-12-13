"""
函数一：下单（HTTP 触发，API 网关把 HTTP 请求包装成 event 交给它）。

这就是一个标准的 AWS Lambda Python handler：def handler(event, context)。
阿里云函数计算的写法几乎一样，也是 handler(event, context)。

读这个文件时，注意分清两部分代码：
  1. 模块顶层的代码：只在「冷启动」时执行一次（新开一个实例时）。适合放加载配置、创建数据库连接这类耗时的事。
  2. handler 里的代码：每次请求都执行。要尽量快，因为按执行时间计费。
"""
import json
import os
import time
import uuid

import cloud

# ======================= 初始化：只在冷启动时执行一次 =======================
_t0 = time.perf_counter()
# 模拟真实函数冷启动时要做的事：加载 SDK、建立数据库连接、读取配置……
time.sleep(int(os.getenv("SIMULATED_INIT_MS", "400")) / 1000)
CATALOG = {1: ("机械键盘", 399), 2: ("无线鼠标", 129), 3: ("显示器", 1299)}
orders = cloud.Table("orders", key="orderId")
INSTANCE_ID = uuid.uuid4().hex[:4]   # 实例编号，用来观察请求落在哪个实例上
invocations = 0                     # 模块级变量：同一个实例里会一直保留，换个实例就从 0 开始
INIT_MS = round((time.perf_counter() - _t0) * 1000)
# ==========================================================================


def _response(status: int, body: dict) -> dict:
    """API 网关要求的返回格式：statusCode + headers + body（字符串）"""
    return {"statusCode": status, "headers": {"Content-Type": "application/json"},
            "body": json.dumps(body, ensure_ascii=False)}


def handler(event: dict, context) -> dict:
    global invocations
    invocations += 1
    try:
        req = json.loads(event.get("body") or "{}")
        product_id, quantity = int(req["productId"]), int(req.get("quantity", 1))
        phone = str(req.get("phone", ""))
    except (ValueError, KeyError, TypeError):
        return _response(400, {"detail": "请求格式不对，需要 productId、quantity、phone"})
    if product_id not in CATALOG or quantity <= 0:
        return _response(422, {"detail": f"商品 {product_id} 不存在或数量不对"})

    time.sleep(0.02)  # 模拟业务处理耗时
    name, price = CATALOG[product_id]
    order = {"orderId": "ORD-" + uuid.uuid4().hex[:6].upper(), "productId": product_id, "name": name,
             "quantity": quantity, "total": price * quantity, "phone": phone}
    # 状态必须放在函数外面：实例随时会被回收，内存里的东西靠不住
    orders.put(order)
    # 发短信这种慢事不在这里做：丢进队列，由另一个函数异步处理
    cloud.queue_send("order-sms", {"orderId": order["orderId"], "phone": phone, "total": order["total"]})
    return _response(201, {**order, "instance": INSTANCE_ID, "invocationsInThisInstance": invocations})
