"""
函数三：每日销售日报（定时触发）。

定时触发器（AWS 是 EventBridge Scheduler，阿里云是函数计算的定时触发器）按 cron 表达式调用函数，
比如 cron(0 0 * * ? *) 表示每天 0 点。event 里只有一些元信息，没有业务数据。

这类「一天只跑一次、一次几秒钟」的任务，是 Serverless 最划算的场景：
如果为它专门开一台服务器，一天 86400 秒里有 86395 秒在空转。
"""
import cloud

orders = cloud.Table("orders", key="orderId")


def handler(event: dict, context) -> dict:
    rows = orders.scan()
    by_product: dict[str, int] = {}
    for o in rows:
        by_product[o["name"]] = by_product.get(o["name"], 0) + o["quantity"]
    top = max(by_product.items(), key=lambda kv: kv[1]) if by_product else ("无", 0)
    report = {"time": event.get("time"), "orders": len(rows), "revenue": sum(o["total"] for o in rows),
              "topProduct": {"name": top[0], "quantity": top[1]}}
    print(f"    [日报] {report}")
    return report
