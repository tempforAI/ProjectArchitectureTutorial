"""运行：python demo.py"""
from order_ddd.application import Item, OrderApplicationService
from order_ddd.domain import Customer, CustomerId, DomainError, Level, Money, Order, PricingService, ProductId
from order_ddd.infrastructure import InMemoryCustomerRepository, InMemoryOrderRepository, RecordingEventPublisher


def try_it(what, fn) -> None:
    try:
        fn()
        print(f"  ❓ {what}：居然成功了")
    except DomainError as e:
        print(f"  🛡️ {what} → 被拒绝：{e}")


def main() -> None:
    customers = InMemoryCustomerRepository(Customer(CustomerId("C1"), "小王", Level.GOLD),
                                           Customer(CustomerId("C2"), "小李", Level.NORMAL))
    events = RecordingEventPublisher(echo=True)
    app = OrderApplicationService(InMemoryOrderRepository(), customers, PricingService(), events)

    print("== 1. 金牌会员下单：同一商品加两次会合并，满 199 享 95 折")
    oid = app.place_order("C1", [Item("P-COFFEE", "挂耳咖啡", 5900, 2), Item("P-CUP", "保温杯", 12900, 1),
                                 Item("P-COFFEE", "挂耳咖啡", 5900, 1)]).value
    o = app.load(oid)
    for line in o.lines:
        print(f"    {line.product_name} × {line.quantity} = {line.subtotal}")
    print(f"    总额 {o.total}，会员优惠 {o.discount}，应付 {o.payable}")

    print("\n== 2. 支付：金额必须和应付一致")
    try_it("少付 1 分", lambda: app.pay(oid, o.payable.cents - 1))
    app.pay(oid, o.payable.cents)
    print(f"  ✅ 支付成功，状态：{app.load(oid).status.value}")

    print("\n== 3. 不变量：聚合根挡住所有不合法的修改")
    try_it("已支付后再加商品", lambda: o.add_item(ProductId("P-X"), "赠品", Money(100), 1))
    try_it("空订单直接提交", lambda: Order.draft(CustomerId("C2")).place())
    try_it("单个商品买 100 件", lambda: Order.draft(CustomerId("C2")).add_item(ProductId("P-1"), "矿泉水", Money(200), 100))

    def too_much_discount():
        d = Order.draft(CustomerId("C2"))
        d.add_item(ProductId("P-1"), "矿泉水", Money(200), 1)
        d.apply_discount(Money(300))

    try_it("优惠超过总额", too_much_discount)
    try_it("一单 6 万元", lambda: app.place_order("C2", [Item("P-TV", "电视", 3_000_000, 2)]))
    try_it("金额是负数", lambda: Money(-1))
    try:
        o.lines.append("偷偷加一行")  # type: ignore[attr-defined]
    except AttributeError:
        print("  🛡️ 绕过聚合根直接改订单行 → 被拒绝：lines 返回的是只读元组")

    print("\n== 4. 取消已支付的订单：事件里会标记需要退款")
    app.cancel(oid, "不想要了")
    try_it("再取消一次", lambda: app.cancel(oid, "手滑"))

    print("\n== 5. 值对象按值比较")
    print(f"  Money(100) == Money(100) → {Money(100) == Money(100)}")
    print(f"  一共发布了 {len(events.published)} 个领域事件")


if __name__ == "__main__":
    main()
