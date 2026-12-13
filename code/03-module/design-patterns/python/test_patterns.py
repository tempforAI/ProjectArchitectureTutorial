"""8 个模式的测试：pytest -q"""
import pytest

import adapter
import chain
import decorator
import factory
import observer
import state_machine as sm
import strategy


def test_strategy_installment_fee():
    checkout = strategy.Checkout([strategy.AlipayStrategy(), strategy.InstallmentStrategy(12)])
    assert checkout.pay("INSTALLMENT_12", "O1", 99900).amount_cents == 107392
    with pytest.raises(ValueError):
        checkout.pay("BITCOIN", "O1", 1)


def test_factory_uses_sandbox_in_dev_and_accepts_new_channel():
    f = factory.PaymentClientFactory()
    assert "sandbox" in f.create("ALIPAY", factory.PayConfig("dev", factory.PROPS)).create_payment("O1", 1)
    f.register("UNIONPAY", lambda cfg: factory.UnionPayClient())
    assert "银联" in f.create("UNIONPAY", factory.PayConfig("prod", {})).create_payment("O1", 1)
    with pytest.raises(KeyError):
        f.create("WECHAT", factory.PayConfig("prod", {}))


def test_template_method_hooks():
    from template_method import LowStockMarkdownReport, SalesCsvReport
    csv = SalesCsvReport().export()
    assert "牛奶" not in csv and csv.endswith("total,17300")
    assert LowStockMarkdownReport().export().endswith("共 2 行")


def test_observer_isolates_failing_listener():
    bus, service, points, sms = observer.build()
    service.place("u2", 2_000_000)          # 仓库订阅者会超时
    assert len(bus.errors) == 1 and points["u2"] == 20000 and sms == ["u2"]


def test_chain_stops_at_first_failure():
    head = chain.default_chain()
    trace: list[str] = []
    r = head.handle(chain.OrderRequest("bad-guy", "SKU-1", 1, "x"), trace)
    assert not r.passed and trace == ["参数", "黑名单"]


def test_state_machine_rejects_illegal_transition():
    machine = sm.OrderStateMachine(sm.ORDER_RULES)
    order = sm.Order("O1", machine)
    with pytest.raises(sm.IllegalTransition):
        order.on(sm.Event.SHIP)
    order.on(sm.Event.PAY)
    order.on(sm.Event.CANCEL)
    assert order.status is sm.Status.CANCELLED and "原路退款" in order.history[-1]


def test_decorator_order_matters():
    base = decorator.BasePrice(32000)
    a = decorator.Coupon(decorator.MemberDiscount(decorator.FullReduction(base, 30000, 4000), 95), 1000)
    b = decorator.FullReduction(decorator.MemberDiscount(decorator.Coupon(base, 1000), 95), 30000, 4000)
    assert (a.price(), b.price()) == (25600, 29450)
    assert decorator.Coupon(decorator.BasePrice(500), 1000).price() == 0


def test_adapter_translates_units_and_errors():
    assert adapter.SfAdapter().create_shipment(adapter.Parcel("O88", "杭州", 1500)) == "SF1500O88"
    with pytest.raises(adapter.ShippingError):
        adapter.JdAdapter().create_shipment(adapter.Parcel("O89", "拉萨", 500))
