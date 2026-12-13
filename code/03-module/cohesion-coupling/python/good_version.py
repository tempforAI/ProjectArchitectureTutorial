"""
正面教材：把 bad_version.py 里的上帝类按「职责」拆开，并且让它们只通过接口说话。

运行：python good_version.py      测试：python -m pytest -q

拆分思路（每个类只有一个「被修改的理由」）：
  PriceCalculator      只管算钱：纯计算，不碰数据库、不发消息  → 高内聚，随便测、随便复用
  Inventory            只管库存：接口（Protocol），具体存在哪里调用方不关心 → 低耦合
  OrderRepository      只管保存订单：接口
  Notifier             只管通知：接口，短信、微信、邮件各是一个实现
  PlaceOrderService    只管「下单流程」这件事：按顺序调用上面几位，自己不做具体活
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Protocol


# ---------------- 数据 ----------------

@dataclass(frozen=True)
class OrderItem:
    """购物车里的一行：哪个商品、买几件、单价（单位：分，用整数避免小数误差）"""
    sku: str
    quantity: int
    unit_price_cents: int

    def subtotal(self) -> int:
        return self.unit_price_cents * self.quantity


class MemberLevel(Enum):
    NORMAL = 100
    SILVER = 95
    GOLD = 90


@dataclass(frozen=True)
class Order:
    id: str
    user_id: str
    items: tuple[OrderItem, ...]
    total_cents: int


# ---------------- 1. 算钱：一个纯粹的计算类 ----------------

class PriceCalculator:
    """只做一件事：给定商品、会员等级、优惠券，算出应付金额。没有任何外部依赖。"""

    def total(self, items: list[OrderItem], level: MemberLevel, coupon: str | None) -> int:
        amount = sum(i.subtotal() for i in items) * level.value // 100
        if coupon == "MINUS20" and amount >= 10000:
            amount -= 2000
        return amount


# ---------------- 2. 对外依赖：全部用接口表示 ----------------
# Python 没有 interface 关键字，typing.Protocol 起同样的作用：只规定「要有哪些方法」

class Inventory(Protocol):
    def has(self, sku: str, quantity: int) -> bool: ...

    def deduct(self, sku: str, quantity: int) -> None: ...


class OrderRepository(Protocol):
    def next_id(self) -> str: ...

    def save(self, order: Order) -> None: ...


class Notifier(Protocol):
    def order_placed(self, order: Order) -> None: ...


# ---------------- 3. 流程编排：只负责「先做什么、后做什么」 ----------------

class PlaceOrderService:
    def __init__(self, inventory: Inventory, calculator: PriceCalculator,
                 repository: OrderRepository, notifier: Notifier) -> None:
        # 依赖从外面传进来（依赖注入），而不是在里面 new。换实现时，这个类一行都不用改。
        self.inventory = inventory
        self.calculator = calculator
        self.repository = repository
        self.notifier = notifier

    def place(self, user_id: str, level: MemberLevel, items: list[OrderItem], coupon: str | None) -> Order:
        if not items:
            raise ValueError("购物车是空的")
        for item in items:
            if not self.inventory.has(item.sku, item.quantity):
                raise RuntimeError(f"{item.sku} 库存不足")
        total = self.calculator.total(items, level, coupon)
        for item in items:
            self.inventory.deduct(item.sku, item.quantity)
        order = Order(self.repository.next_id(), user_id, tuple(items), total)
        self.repository.save(order)
        self.notifier.order_placed(order)
        return order


# ---------------- 4. 接口的具体实现（可以随时替换） ----------------

class InMemoryInventory:
    def __init__(self, init: dict[str, int]) -> None:
        self.stock = dict(init)

    def has(self, sku: str, quantity: int) -> bool:
        return self.stock.get(sku, 0) >= quantity

    def deduct(self, sku: str, quantity: int) -> None:
        self.stock[sku] -= quantity


class InMemoryOrderRepository:
    def __init__(self) -> None:
        self.saved: list[Order] = []

    def next_id(self) -> str:
        return f"O{len(self.saved) + 1}"

    def save(self, order: Order) -> None:
        self.saved.append(order)


class SmsNotifier:
    def order_placed(self, order: Order) -> None:
        print(f"    📱 [短信] 订单 {order.id} 已创建，金额 {order.total_cents / 100} 元")


class WeChatNotifier:
    """新需求：微信通知。只需要新增这一个类，其他代码一行不改。"""

    def order_placed(self, order: Order) -> None:
        print(f"    💬 [微信模板消息] 您的订单 {order.id} 已创建")


class FakeNotifier:
    """测试专用：什么也不发，只记下「被通知过几次」"""

    def __init__(self) -> None:
        self.received: list[str] = []

    def order_placed(self, order: Order) -> None:
        self.received.append(order.id)


# ---------------- 演示 ----------------

def cart() -> list[OrderItem]:
    return [OrderItem("SKU-APPLE", 4, 500), OrderItem("SKU-MILK", 1, 1200)]


def check(ok: bool, what: str) -> None:
    if not ok:
        raise AssertionError(f"❌ 检查失败：{what}")
    print(f"  ✅ {what}")


def main() -> None:
    print("场景 1：单独测「算钱」，不需要数据库、不会发短信")
    calc = PriceCalculator()
    check(calc.total(cart(), MemberLevel.GOLD, None) == 2880, "金卡 9 折：3200 分 → 2880 分")
    check(calc.total(cart(), MemberLevel.NORMAL, "MINUS20") == 3200, "不满 100 元，满减券不生效")
    big = [OrderItem("SKU-MILK", 10, 1200)]
    check(calc.total(big, MemberLevel.SILVER, "MINUS20") == 9400, "银卡 95 折后 11400 分，再减 2000 分 = 9400 分")

    print("\n场景 2：正常下单（短信通知）")
    inventory = InMemoryInventory({"SKU-APPLE": 10, "SKU-MILK": 2})
    repo = InMemoryOrderRepository()
    service = PlaceOrderService(inventory, calc, repo, SmsNotifier())
    o1 = service.place("u1", MemberLevel.GOLD, cart(), None)
    check(o1.total_cents == 2880 and inventory.stock["SKU-APPLE"] == 6, "订单金额正确，苹果库存 10 → 6")

    print("\n场景 3：产品经理说「改成微信通知」：只换一个参数，PlaceOrderService 零改动")
    wechat = PlaceOrderService(inventory, calc, repo, WeChatNotifier())
    wechat.place("u1", MemberLevel.NORMAL, [OrderItem("SKU-APPLE", 1, 500)], None)
    check(len(repo.saved) == 2, "第二笔订单已保存")

    print("\n场景 4：测试下单流程：用假的通知器，不花一分钱")
    fake = FakeNotifier()
    test_service = PlaceOrderService(InMemoryInventory({"SKU-MILK": 1}), calc, InMemoryOrderRepository(), fake)
    try:
        test_service.place("u2", MemberLevel.NORMAL, [OrderItem("SKU-MILK", 5, 1200)], None)
        check(False, "库存不足时应该报错")
    except RuntimeError as e:
        check("库存不足" in str(e) and not fake.received, "库存不足时报错，并且没有发出任何通知")

    print("\n全部检查通过 🎉")


if __name__ == "__main__":
    main()
