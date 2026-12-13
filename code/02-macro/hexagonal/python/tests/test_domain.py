"""领域对象的测试：纯 Python，不需要 FastAPI、不需要数据库"""
import pytest

from shop.domain import DomainError, Kind, Order, OrderLine


def test_满300减30():
    order = Order.place("u1", [OrderLine(1, "机械键盘", 299, 2)])
    assert (order.amount, order.discount, order.total) == (598, 30, 568)


def test_不满300不减():
    assert Order.place("u1", [OrderLine(2, "无线鼠标", 99, 3)]).total == 297


def test_购物车不能为空():
    with pytest.raises(DomainError) as e:
        Order.place("u1", [])
    assert e.value.kind is Kind.INVALID
