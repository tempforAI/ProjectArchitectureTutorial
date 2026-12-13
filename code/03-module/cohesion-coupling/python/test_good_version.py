"""用 pytest 测「好版本」。注意：每个测试都不需要数据库、不需要网络，几毫秒就跑完。"""
import pytest

from good_version import (FakeNotifier, InMemoryInventory, InMemoryOrderRepository, MemberLevel, OrderItem,
                          PlaceOrderService, PriceCalculator)


def make_service(stock):
    notifier = FakeNotifier()
    repo = InMemoryOrderRepository()
    inventory = InMemoryInventory(stock)
    return PlaceOrderService(inventory, PriceCalculator(), repo, notifier), inventory, repo, notifier


@pytest.mark.parametrize("level, coupon, items, expected", [
    (MemberLevel.NORMAL, None, [OrderItem("A", 2, 500)], 1000),
    (MemberLevel.GOLD, None, [OrderItem("A", 4, 500), OrderItem("B", 1, 1200)], 2880),
    (MemberLevel.SILVER, "MINUS20", [OrderItem("B", 10, 1200)], 9400),
    (MemberLevel.NORMAL, "MINUS20", [OrderItem("A", 2, 500)], 1000),   # 不满 100 元，券不生效
])
def test_price_calculator_is_pure(level, coupon, items, expected):
    # 高内聚的好处：算钱这件事可以单独测，想测多少种组合都行
    assert PriceCalculator().total(items, level, coupon) == expected


def test_place_order_deducts_stock_saves_and_notifies():
    service, inventory, repo, notifier = make_service({"A": 10})
    order = service.place("u1", MemberLevel.NORMAL, [OrderItem("A", 3, 500)], None)
    assert order.total_cents == 1500
    assert inventory.stock["A"] == 7
    assert repo.saved == [order]
    assert notifier.received == [order.id]


def test_out_of_stock_changes_nothing():
    service, inventory, repo, notifier = make_service({"A": 1})
    with pytest.raises(RuntimeError, match="库存不足"):
        service.place("u1", MemberLevel.NORMAL, [OrderItem("A", 3, 500)], None)
    assert inventory.stock["A"] == 1 and repo.saved == [] and notifier.received == []


def test_empty_cart_rejected():
    service, *_ = make_service({})
    with pytest.raises(ValueError):
        service.place("u1", MemberLevel.NORMAL, [], None)
