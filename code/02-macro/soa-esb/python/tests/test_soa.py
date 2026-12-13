"""
不启动三个进程，在一个测试进程里验证：XML 转换、ERP 的业务逻辑、订单系统的补偿。
真正的跨进程调用，用 scripts/demo.py 体验。
"""
from fastapi.testclient import TestClient

from soa import erp_service, order_service
from soa.xmlmsg import from_xml, to_xml

erp = TestClient(erp_service.app)
orders = TestClient(order_service.app)


def setup_function():
    erp.post("/admin/reset")
    orders.post("/admin/reset")


def fake_bus(service: str, body: dict) -> dict:
    """测试用的「总线」：和真总线一样做 JSON → XML → JSON，只是不走网络"""
    resp = erp.post("/erp", content=to_xml(service.split(".")[1], body))
    data = from_xml(resp.text)[1]
    if resp.status_code != 200:
        raise order_service.BusError(404 if data["code"] == "NOT_FOUND" else 502, data["message"])
    return data


def test_xml_round_trip():
    xml = to_xml("reserve", {"productId": 1, "quantity": 2})
    assert xml == "<reserve><productId>1</productId><quantity>2</quantity></reserve>"
    assert from_xml("<r><ok>true</ok><left>8</left><name>键盘</name></r>") == ("r", {"ok": True, "left": 8, "name": "键盘"})


def test_erp_speaks_xml_and_returns_fault():
    ok = erp.post("/erp", content="<reserve><productId>1</productId><quantity>2</quantity></reserve>")
    assert ok.text == "<reserveResult><ok>true</ok><left>8</left></reserveResult>"
    bad = erp.post("/erp", content="<getProduct><productId>99</productId></getProduct>")
    assert bad.status_code == 500 and "<code>NOT_FOUND</code>" in bad.text


def test_order_success(monkeypatch):
    monkeypatch.setattr(order_service, "bus", fake_bus)
    r = orders.post("/orders", json={"userId": "u1", "items": [{"productId": 1, "quantity": 2}]})
    assert r.status_code == 200 and r.json()["total"] == 568


def test_insufficient_stock_is_compensated(monkeypatch):
    monkeypatch.setattr(order_service, "bus", fake_bus)
    r = orders.post("/orders", json={"userId": "u2", "items": [{"productId": 2, "quantity": 1},
                                                              {"productId": 3, "quantity": 5}]})
    assert r.status_code == 409
    assert r.json()["error"] == "库存不足：显示器 只剩 2 件"
    stock = from_xml(erp.post("/erp", content="<getProduct><productId>2</productId></getProduct>").text)[1]
    assert stock["stock"] == 5          # 鼠标先被扣了 1 件，又被补偿还回去了
