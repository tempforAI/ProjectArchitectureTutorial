"""
模拟「云上的托管服务」：一张键值表（相当于 DynamoDB / 表格存储）和消息队列（相当于 SQS / 消息服务 MNS）。

为什么函数不能把数据存在自己的内存里？
因为函数实例随时会被平台回收，也可能同时有好几个实例在跑，每个实例的内存互不相通。
所以 Serverless 里，凡是要「留下来」的东西，都要放到函数外面的托管服务里。

真实 AWS 上，这两样分别是：
    boto3.resource("dynamodb").Table("orders").put_item(Item=order)
    boto3.client("sqs").send_message(QueueUrl=..., MessageBody=json.dumps(msg))
"""
import json
import os
import threading
import uuid

DATA_DIR = os.getenv("DATA_DIR", os.path.join(os.path.dirname(os.path.abspath(__file__)), "data"))
_lock = threading.Lock()
_queues: dict[str, list[dict]] = {}


class Table:
    """一张存在 JSON 文件里的表，按主键存取"""

    def __init__(self, name: str, key: str):
        self.path = os.path.join(DATA_DIR, f"{name}.json")
        self.key = key

    def _load(self) -> dict:
        if not os.path.exists(self.path):
            return {}
        with open(self.path, encoding="utf-8") as f:
            return json.load(f)

    def put(self, item: dict) -> None:
        with _lock:
            os.makedirs(DATA_DIR, exist_ok=True)
            data = self._load()
            data[item[self.key]] = item
            with open(self.path, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=1)

    def scan(self) -> list[dict]:
        with _lock:
            return list(self._load().values())


def queue_send(queue: str, body: dict) -> None:
    """往队列里放一条消息。消息会被平台攒成一批，触发订阅了这个队列的函数"""
    with _lock:
        _queues.setdefault(queue, []).append({"messageId": uuid.uuid4().hex[:8], "body": json.dumps(body,
                                                                                                    ensure_ascii=False)})


def queue_take(queue: str, max_batch: int = 10) -> list[dict]:
    """平台从队列里取一批消息（最多 max_batch 条）交给函数"""
    with _lock:
        q = _queues.setdefault(queue, [])
        batch, _queues[queue] = q[:max_batch], q[max_batch:]
        return batch


def queue_put_back(queue: str, records: list[dict]) -> None:
    """处理失败的消息放回队列，等下次重试"""
    with _lock:
        _queues.setdefault(queue, []).extend(records)


def queue_size(queue: str) -> int:
    with _lock:
        return len(_queues.get(queue, []))


def reset() -> None:
    with _lock:
        _queues.clear()
        if os.path.isdir(DATA_DIR):
            for name in os.listdir(DATA_DIR):
                if name.endswith(".json"):
                    os.remove(os.path.join(DATA_DIR, name))
