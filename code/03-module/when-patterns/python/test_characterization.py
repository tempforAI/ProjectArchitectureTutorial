"""
同一张样例表，分别跑在 v2 和 v3 上：pytest -q
重构的每一小步都跑一次：全绿才能继续下一步，红了就撤回上一步。
"""
import pytest

import v1_if_else
import v2_if_else_grown
import v3_strategy
from cases import CASES
from model import ShippingOrder


@pytest.mark.parametrize("impl", [v2_if_else_grown, v3_strategy], ids=["v2", "v3"])
@pytest.mark.parametrize("name,order,expected", CASES, ids=[c[0] for c in CASES])
def test_same_behaviour(impl, name, order, expected):
    if isinstance(expected, str):
        with pytest.raises(ValueError) as e:
            impl.fee(order)
        assert str(e.value) == expected
    else:
        assert impl.fee(order) == expected


def test_v1_two_kinds():
    assert v1_if_else.fee(ShippingOrder("STANDARD", 1500, "杭州", 5000)) == 1000
    assert v1_if_else.fee(ShippingOrder("STANDARD", 1500, "杭州", 9900)) == 0
    assert v1_if_else.fee(ShippingOrder("SAME_CITY", 1500, "上海", 5000)) == 1200


def test_v3_rejects_duplicate_kind():
    with pytest.raises(ValueError):
        v3_strategy.rule("PICKUP")(lambda o: 1)
