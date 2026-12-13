"""SOLID 五个例子的测试：每条原则都验证「正例做到了反例做不到的事」。"""
from decimal import Decimal

import pytest

import dip
import isp
import lsp
import ocp
import srp


def test_srp_tax_and_format_change_independently():
    lines = [srp.Line("苹果", 2000), srp.Line("牛奶", 1200)]
    archive = srp.InvoiceArchive()
    text = srp.InvoiceService(srp.TaxCalculator(6), srp.TextFormatter(), archive).issue("O1", lines)
    html = srp.InvoiceService(srp.TaxCalculator(6), srp.HtmlFormatter(), archive).issue("O2", lines)
    assert "税额 192" in text and "税额 192 分" in html
    assert srp.TaxCalculator(13).tax(lines) == 416   # 改税率不影响排版


def test_ocp_new_rule_without_touching_calculator():
    o = ocp.Order(25800, True, True, "FRI")
    base = [ocp.BaseRule(), ocp.FirstOrderRule(), ocp.BirthdayRule()]
    assert ocp.PointsCalculator(base).points(o) == ocp.bad_points(o) == 716
    assert ocp.PointsCalculator(base + [ocp.FridayRule()]).points(o) == 766


def test_lsp_bad_subclass_breaks_caller():
    with pytest.raises(NotImplementedError):
        lsp.refund_all([lsp.WechatPayment("O1", 1), lsp.CashOnDeliveryPayment("O2", 2)])


def test_lsp_good_design_never_breaks():
    result = lsp.after_sale([lsp.Alipay("O1", 1), lsp.CashOnDelivery("O2", 2)])
    assert result[0] == "支付宝原路退回 1" and "转人工" in result[1]


def test_isp_small_interfaces():
    assert "3.5" in isp.ship_fresh_food(isp.SfExpress(), "O1")
    with pytest.raises(TypeError):
        isp.ship_fresh_food(isp.CityCourier(), "O1")   # type: ignore[arg-type]


def test_dip_inject_fake_rate_no_network():
    dip.BankRateSdk.calls = 0
    service = dip.CrossBorderPriceService(dip.FixedRateProvider("6.5"))
    assert service.cny_price_cents(10000) == 65000
    assert dip.BankRateSdk.calls == 0
    assert isinstance(dip.FixedRateProvider("1").rate("USD", "CNY"), Decimal)
