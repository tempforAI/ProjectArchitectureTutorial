"""运行：python demo.py"""
import v1_if_else
import v2_if_else_grown
import v3_strategy
from cases import CASES
from model import ShippingOrder


def run(fn, order):
    try:
        return str(fn(order))
    except ValueError as e:
        return f"报错：{e}"


def main() -> None:
    print("== v1：两种配送方式，if-else 最清楚")
    print(f"  普通快递 1.5kg 50 元 → {v1_if_else.fee(ShippingOrder('STANDARD', 1500, '杭州', 5000))} 分")
    print(f"  同城配送 上海 50 元   → {v1_if_else.fee(ShippingOrder('SAME_CITY', 1500, '上海', 5000))} 分")

    print("\n== 特征测试：v2（一大坨 if-else）和 v3（策略）对每个样例的结果必须一模一样")
    same = 0
    for name, order, _ in CASES:
        a, b = run(v2_if_else_grown.fee, order), run(v3_strategy.fee, order)
        same += a == b
        # 结果一致时只打印一份；不一致时把两边都打出来
        print(f"  ✅ {name} → {a}" if a == b else f"  ❌ {name} → v2={a}，v3={b}")
    print(f"  一致 {same} / {len(CASES)}")

    print("\n== 重构之后加新需求：「夜间配送」每单 20 元，只需新增一条规则")

    @v3_strategy.rule("NIGHT")
    def night(o: ShippingOrder) -> int:
        return 2000

    print(f"  夜间配送 → {v3_strategy.fee(ShippingOrder('NIGHT', 1000, '上海', 0))} 分")
    print(f"  现在支持：{list(v3_strategy.RULES)}")


if __name__ == "__main__":
    main()
