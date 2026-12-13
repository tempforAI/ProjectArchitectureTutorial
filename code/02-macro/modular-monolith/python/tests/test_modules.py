"""
不起 HTTP 服务器，直接测「模块之间怎么协作」。
重点看：通知模块挂了，下单照样成功；修好以后，没处理的事件还能补发。
"""
import time

from fastapi.testclient import TestClient

from shop.main import app
from shop.shared import events

client = TestClient(app)


def wait_until(cond, timeout=3.0):
    end = time.time() + timeout
    while time.time() < end:
        if cond():
            return True
        time.sleep(0.05)
    return False


def setup_function():
    client.post("/admin/reset")


def test_order_publishes_event_and_notification_reacts():
    r = client.post("/orders", json={"userId": "u7", "items": [{"productId": 1, "quantity": 2}]})
    assert r.status_code == 200
    assert r.json()["total"] == 568
    assert wait_until(lambda: len(client.get("/notifications").json()) == 1)
    assert client.get("/inventory").json()["1"] == 8


def test_insufficient_stock_rolls_back_everything():
    r = client.post("/orders", json={"userId": "u7", "items": [{"productId": 1, "quantity": 1},
                                                            {"productId": 3, "quantity": 5}]})
    assert r.status_code == 409
    assert client.get("/inventory").json() == {"1": 10, "2": 5, "3": 2}   # 键盘没被扣
    assert events.incomplete() == []                                    # 事件也没登记


def test_broken_sms_does_not_break_order_and_can_be_resubmitted():
    client.post("/admin/sms-broken", params={"broken": True})
    r = client.post("/orders", json={"userId": "u8", "items": [{"productId": 2, "quantity": 1}]})
    assert r.status_code == 200
    assert wait_until(lambda: len(events.incomplete()) == 1)
    assert client.get("/notifications").json() == []
    client.post("/admin/sms-broken", params={"broken": False})
    assert client.post("/admin/events/resubmit").json() == {"resubmitted": 1}
    assert len(client.get("/notifications").json()) == 1
    assert events.incomplete() == []
