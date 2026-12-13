"""
分层的一个直接好处：业务层可以脱离 HTTP 单独测试。
这里没有启动 FastAPI、没有发 HTTP 请求，直接创建对象调用 place_order，毫秒级跑完。
运行：pytest -q
"""
import pytest

from app.domain import BusinessError
from app.repositories import OrderRepository, ProductRepository, StockRepository, TransactionRunner
from app.services import Item, NotificationService, OrderService


@pytest.fixture
def ctx():
    stock, orders = StockRepository(), OrderRepository()
    svc = OrderService(ProductRepository(), stock, orders, TransactionRunner(stock, orders), NotificationService())
    return svc, stock


def test_满300减30(ctx):
    svc, stock = ctx
    o = svc.place_order("u1", [Item(1, 2)])
    assert (o.amount, o.discount, o.total) == (598, 30, 568)
    assert stock.find_quantity(1) == 8


def test_不满300不减(ctx):
    svc, _ = ctx
    o = svc.place_order("u1", [Item(2, 1)])
    assert (o.discount, o.total) == (0, 99)


def test_库存不足时整单回滚(ctx):
    svc, stock = ctx
    with pytest.raises(BusinessError) as e:
        svc.place_order("u1", [Item(2, 1), Item(3, 5)])
    assert e.value.kind == BusinessError.CONFLICT
    assert stock.find_quantity(2) == 5, "鼠标的库存应该被回滚"
