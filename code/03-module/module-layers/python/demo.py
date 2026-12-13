"""演示：对充血版和贫血版各发同样的 5 个请求，看状态码和库存。

    python demo.py
不起端口，用 FastAPI 的 TestClient 在进程内调用。
"""
from __future__ import annotations

import os
import sqlite3
import tempfile
import warnings

# 新版 starlette 对 TestClient 用 httpx 给出弃用提醒，不影响演示，先静音
warnings.filterwarnings("ignore", message=".*httpx.*")

from fastapi.testclient import TestClient

from app.main import create_app

CASES = [
    ("正常下单", [{"sku": "PEN", "quantity": 2}, {"sku": "BOOK", "quantity": 1}, {"sku": "PEN", "quantity": 3}]),
    ("数量 0", [{"sku": "PEN", "quantity": 0}]),
    ("同款 60+60", [{"sku": "PEN", "quantity": 60}, {"sku": "PEN", "quantity": 60}]),
    ("11 台电视", [{"sku": "TV", "quantity": 11}]),
    ("杯子库存不足", [{"sku": "PEN", "quantity": 2}, {"sku": "MUG", "quantity": 5}]),
]


def stock(db: str, sku: str) -> int:
    with sqlite3.connect(db) as conn:
        return conn.execute("SELECT stock FROM product WHERE sku = ?", (sku,)).fetchone()[0]


def main() -> None:
    for base in ("/api/orders", "/api/anemic/orders"):
        db = os.path.join(tempfile.mkdtemp(), "demo.db")
        client = TestClient(create_app(db))
        print(f"== {base}")
        for name, items in CASES:
            r = client.post(base, json={"items": items})
            body = r.json()
            detail = body.get("total") or body.get("code")
            print(f"  {name}：{r.status_code} {detail}，笔库存 {stock(db, 'PEN')}")
    print("两种写法的输出应该完全一样；最后一行笔库存仍是 95，说明杯子失败时笔的扣减被回滚了。")


if __name__ == "__main__":
    main()
