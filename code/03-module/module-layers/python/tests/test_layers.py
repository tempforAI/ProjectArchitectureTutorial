from __future__ import annotations

import sqlite3

import pytest
from fastapi.testclient import TestClient

from app import pitfall
from app.domain import DomainError, Order, Product
from app.infrastructure import connect, init_db
from app.main import create_app

BASES = ["/api/orders", "/api/anemic/orders"]


@pytest.fixture
def db(tmp_path) -> str:
    return str(tmp_path / "shop.db")


@pytest.fixture
def client(db) -> TestClient:
    return TestClient(create_app(db))


def stock(db: str, sku: str) -> int:
    with sqlite3.connect(db) as conn:
        return conn.execute("SELECT stock FROM product WHERE sku = ?", (sku,)).fetchone()[0]


def order_count(db: str) -> int:
    with sqlite3.connect(db) as conn:
        return conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0]


@pytest.mark.parametrize("base", BASES)
def test_place_ok_merges_and_deducts(client, db, base):
    r = client.post(base, json={"items": [
        {"sku": "PEN", "quantity": 2}, {"sku": "BOOK", "quantity": 1}, {"sku": "PEN", "quantity": 3}]})
    assert r.status_code == 201
    body = r.json()
    assert body["total_cents"] == 5 * 1500 + 4500
    assert body["total"] == "120.00"
    assert len(body["lines"]) == 2
    assert stock(db, "PEN") == 95 and stock(db, "BOOK") == 9


@pytest.mark.parametrize("base", BASES)
def test_format_validation_is_400(client, db, base):
    r = client.post(base, json={"items": [{"sku": "", "quantity": 0}]})
    assert r.status_code == 400
    assert r.json()["fields"] == ["items.0.quantity: 数量至少为 1", "items.0.sku: sku 不能为空"]
    assert client.post(base, json={"items": []}).status_code == 400
    assert order_count(db) == 0


@pytest.mark.parametrize("base", BASES)
def test_merged_quantity_is_domain_rule(client, db, base):
    r = client.post(base, json={"items": [{"sku": "PEN", "quantity": 60}, {"sku": "PEN", "quantity": 60}]})
    assert r.status_code == 422
    assert r.json()["code"] == "LINE_QUANTITY_LIMIT"
    assert stock(db, "PEN") == 100


@pytest.mark.parametrize("base", BASES)
def test_total_limit(client, base):
    r = client.post(base, json={"items": [{"sku": "TV", "quantity": 11}]})
    assert (r.status_code, r.json()["code"]) == (422, "TOTAL_LIMIT")


@pytest.mark.parametrize("base", BASES)
def test_unknown_product(client, base):
    r = client.post(base, json={"items": [{"sku": "NOPE", "quantity": 1}]})
    assert (r.status_code, r.json()["code"]) == (422, "PRODUCT_NOT_FOUND")


@pytest.mark.parametrize("base", BASES)
def test_rollback_when_second_item_fails(client, db, base):
    r = client.post(base, json={"items": [{"sku": "PEN", "quantity": 2}, {"sku": "MUG", "quantity": 5}]})
    assert (r.status_code, r.json()["code"]) == (422, "INSUFFICIENT_STOCK")
    assert stock(db, "PEN") == 100, "第一件的扣减要被回滚"
    assert order_count(db) == 0


def test_get_order(client):
    created = client.post("/api/orders", json={"items": [{"sku": "BOOK", "quantity": 2}]}).json()
    r = client.get(f"/api/orders/{created['id']}")
    assert r.status_code == 200
    assert r.json()["total_cents"] == 9000
    assert r.json()["lines"][0]["name"] == "设计模式"
    assert client.get("/api/orders/9999").status_code == 404


def test_pitfall_commit_per_repository_call(db):
    init_db(db)
    conn = connect(db)
    with pytest.raises(DomainError):
        pitfall.deduct_all(conn, {"PEN": 2, "MUG": 5})
    conn.close()
    assert stock(db, "PEN") == 98, "事务边界放在仓储层：第一件已经提交，回不来了"


# 下面是领域层的纯单元测试：不用 FastAPI、不用数据库
PEN = Product("PEN", "中性笔", 1500)
TV = Product("TV", "电视机", 499900)


def test_domain_merge_and_limit_keeps_state():
    order = Order()
    order.add_line(PEN, 60)
    with pytest.raises(DomainError) as e:
        order.add_line(PEN, 60)
    assert e.value.code == "LINE_QUANTITY_LIMIT"
    assert order.lines[0].quantity == 60


def test_domain_total_limit_keeps_state():
    order = Order()
    order.add_line(TV, 10)
    with pytest.raises(DomainError) as e:
        order.add_line(TV, 1)
    assert e.value.code == "TOTAL_LIMIT"
    assert order.total_cents == 4_999_000


def test_domain_place_rules():
    with pytest.raises(DomainError):
        Order().place()
    order = Order()
    order.add_line(PEN, 1)
    order.place()
    with pytest.raises(DomainError) as e:
        order.add_line(PEN, 1)
    assert e.value.code == "ORDER_NOT_EDITABLE"


def test_domain_lines_read_only():
    order = Order()
    order.add_line(PEN, 1)
    assert isinstance(order.lines, tuple)
