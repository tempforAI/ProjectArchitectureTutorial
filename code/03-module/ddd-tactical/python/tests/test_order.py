"""pytest -q（在 python 目录下运行）"""
import pytest

from order_ddd.application import Item, OrderApplicationService
from order_ddd.domain import (Customer, CustomerId, DomainError, Level, Money, Order, OrderCancelled, OrderPaid,
                              OrderPlaced, OrderStatus, PricingService, ProductId)
from order_ddd.infrastructure import InMemoryCustomerRepository, InMemoryOrderRepository, RecordingEventPublisher

COFFEE = ProductId("P-COFFEE")


def draft_with_coffee(qty: int) -> Order:
    o = Order.draft(CustomerId("C1"))
    o.add_item(COFFEE, "挂耳咖啡", Money(5900), qty)
    return o


# ---------------- 值对象
def test_money_is_value_object():
    a = Money(100)
    assert a == Money(100) and (a + Money(50)).cents == 150 and a.cents == 100
    with pytest.raises(DomainError):
        Money(-1)
    with pytest.raises(DomainError):
        Money(100) - Money(101)
    with pytest.raises(DomainError):
        Money(100) + Money(100, "USD")
    assert Money(30600).percent(95).cents == 29070 and Money(1).percent(95).cents == 1


# ---------------- 聚合（不需要数据库，new 出来就能测）
def test_same_product_merges():
    o = draft_with_coffee(2)
    o.add_item(COFFEE, "挂耳咖啡", Money(5900), 3)
    assert len(o.lines) == 1 and o.item_count == 5 and o.total == Money(29500)


def test_max_twenty_lines():
    o = Order.draft(CustomerId("C1"))
    for i in range(20):
        o.add_item(ProductId(f"P{i}"), f"商品{i}", Money(100), 1)
    with pytest.raises(DomainError):
        o.add_item(ProductId("P20"), "多一个", Money(100), 1)


def test_merge_over_99_rejected_and_state_kept():
    o = draft_with_coffee(60)
    with pytest.raises(DomainError):
        o.add_item(COFFEE, "挂耳咖啡", Money(5900), 40)
    assert o.item_count == 60


def test_discount_clamped_after_quantity_change():
    o = draft_with_coffee(2)
    o.apply_discount(Money(10000))
    o.change_quantity(COFFEE, 1)
    assert o.discount == Money(5900) and o.payable == Money.zero()


def test_place_emits_event_once():
    o = draft_with_coffee(1)
    o.place()
    events = o.pull_events()
    assert len(events) == 1 and isinstance(events[0], OrderPlaced)
    assert o.pull_events() == []
    with pytest.raises(DomainError):
        o.place()


def test_pay_rules():
    o = draft_with_coffee(1)
    with pytest.raises(DomainError):
        o.pay(Money(5900))
    o.place()
    with pytest.raises(DomainError):
        o.pay(Money(5899))
    o.pay(Money(5900))
    assert o.status is OrderStatus.PAID


def test_cancel_paid_needs_refund():
    o = draft_with_coffee(1)
    o.place()
    o.pay(Money(5900))
    o.pull_events()
    o.cancel("不想要了")
    e = o.pull_events()[0]
    assert isinstance(e, OrderCancelled) and e.refund_needed
    with pytest.raises(DomainError):
        o.cancel("再取消")


def test_cannot_modify_after_place():
    o = draft_with_coffee(1)
    o.place()
    with pytest.raises(DomainError):
        o.change_quantity(COFFEE, 2)
    with pytest.raises(DomainError):
        o.remove_item(COFFEE)
    assert isinstance(o.lines, tuple)


def test_over_50000_must_split():
    o = Order.draft(CustomerId("C1"))
    o.add_item(ProductId("P-TV"), "电视", Money(3_000_000), 2)
    with pytest.raises(DomainError):
        o.place()
    assert o.status is OrderStatus.DRAFT


# ---------------- 应用服务
@pytest.fixture
def env():
    customers = InMemoryCustomerRepository(Customer(CustomerId("GOLD"), "金牌", Level.GOLD),
                                           Customer(CustomerId("NORMAL"), "普通", Level.NORMAL))
    events = RecordingEventPublisher()
    return OrderApplicationService(InMemoryOrderRepository(), customers, PricingService(), events), events


def test_gold_member_discount(env):
    app, _ = env
    oid = app.place_order("GOLD", [Item("P1", "保温杯", 12900, 2)]).value
    assert app.load(oid).payable == Money(24510)


def test_no_discount_below_threshold_or_normal(env):
    app, _ = env
    a = app.place_order("GOLD", [Item("P1", "保温杯", 12900, 1)]).value
    b = app.place_order("NORMAL", [Item("P1", "保温杯", 12900, 2)]).value
    assert app.load(a).discount == Money.zero() and app.load(b).discount == Money.zero()


def test_failed_place_publishes_nothing(env):
    app, events = env
    with pytest.raises(DomainError):
        app.place_order("NORMAL", [])
    assert events.published == []


def test_full_flow_three_events(env):
    app, events = env
    oid = app.place_order("NORMAL", [Item("P1", "保温杯", 12900, 1)]).value
    app.pay(oid, 12900)
    app.cancel(oid, "七天无理由")
    assert [type(e) for e in events.published] == [OrderPlaced, OrderPaid, OrderCancelled]
