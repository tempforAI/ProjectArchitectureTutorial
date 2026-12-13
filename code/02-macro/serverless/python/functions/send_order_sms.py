"""
函数二：发下单短信（队列触发）。

平台把队列里的消息攒成一批（最多 10 条），一次交给函数，event 长这样：
    {"Records": [{"messageId": "...", "body": "{...}"}, ...]}

一批里有一条失败怎么办？如果直接抛异常，整批都会被重试，已经发过短信的用户会收到第二条。
正确做法是返回 batchItemFailures，只告诉平台「哪几条失败了」，平台只重试那几条。
（AWS Lambda 的 SQS 触发器要打开 ReportBatchItemFailures 才支持这种返回。）
"""
import json
import re
import time

sent = 0  # 本实例发出的短信数


def handler(event: dict, context) -> dict:
    global sent
    failures = []
    for record in event.get("Records", []):
        msg = json.loads(record["body"])
        phone = msg.get("phone", "")
        if not re.fullmatch(r"1\d{10}", phone):
            print(f"    [短信] ✗ {msg['orderId']} 手机号 {phone!r} 不对，标记为失败")
            failures.append({"itemIdentifier": record["messageId"]})
            continue
        time.sleep(0.05)  # 模拟调用短信平台
        sent += 1
        print(f"    [短信] ✓ 给 {phone[:3]}****{phone[-4:]} 发送：订单 {msg['orderId']} 已下单，共 {msg['total']} 元")
    return {"batchItemFailures": failures}
