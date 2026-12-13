"""
TCC 骨架（Try - Confirm - Cancel），单文件可运行：python tcc_demo.py

对应正文：chapters/05-distributed/04-distributed-transactions.md 的 5.4.6 节

这不是一个能直接上生产的框架（生产上用 Seata 的 TCC 模式，或者自研），
而是把 TCC 每个参与方必须处理的三件事写清楚：
1. 幂等：Confirm、Cancel 可能被重复调用
2. 空回滚：Try 根本没执行（比如 Try 的请求丢了），Cancel 却来了，要能正常返回
3. 悬挂：Cancel 先到、Try 后到（Try 的请求在网络里堵了很久），Try 不能再执行，否则资源被冻结后永远没人释放

做法都一样：每个参与方一张「事务记录表」，按全局事务号 xid 记下 TRIED / CONFIRMED / CANCELLED。
"""
from __future__ import annotations


class Account:
    """账户服务的 TCC 参与方：Try 冻结金额，Confirm 扣掉冻结的金额，Cancel 解冻"""

    def __init__(self, name: str, balance: int):
        self.name = name
        self.balance = balance      # 可用余额
        self.frozen = 0             # 冻结金额：Try 阶段预留的资源，别人用不了
        self.tx: dict[str, tuple[str, int]] = {}    # 事务记录表：xid → (状态, 金额)

    def try_(self, xid: str, amount: int) -> bool:
        state = self.tx.get(xid)
        if state is not None and state[0] == "CANCELLED":
            print(f"   [{self.name}] Try  {xid}：已经回滚过了，拒绝执行（防悬挂）")
            return False
        if state is not None:
            print(f"   [{self.name}] Try  {xid}：重复调用，直接返回（幂等）")
            return True
        if self.balance < amount:
            print(f"   [{self.name}] Try  {xid}：余额不足")
            return False
        self.balance -= amount
        self.frozen += amount
        self.tx[xid] = ("TRIED", amount)
        print(f"   [{self.name}] Try  {xid}：冻结 {amount}，可用 {self.balance}，冻结 {self.frozen}")
        return True

    def confirm(self, xid: str) -> None:
        state = self.tx.get(xid)
        if state is None or state[0] != "TRIED":
            print(f"   [{self.name}] Confirm {xid}：状态是 {state[0] if state else '无记录'}，直接返回（幂等）")
            return
        self.frozen -= state[1]               # 冻结的钱真正扣掉
        self.tx[xid] = ("CONFIRMED", state[1])
        print(f"   [{self.name}] Confirm {xid}：扣掉冻结的 {state[1]}，可用 {self.balance}，冻结 {self.frozen}")

    def cancel(self, xid: str) -> None:
        state = self.tx.get(xid)
        if state is None:
            # 空回滚：Try 没执行过。记一笔 CANCELLED，后面迟到的 Try 看到它就不会执行
            self.tx[xid] = ("CANCELLED", 0)
            print(f"   [{self.name}] Cancel {xid}：没有 Try 记录，空回滚，记下 CANCELLED")
            return
        if state[0] != "TRIED":
            print(f"   [{self.name}] Cancel {xid}：状态是 {state[0]}，直接返回（幂等）")
            return
        self.balance += state[1]
        self.frozen -= state[1]
        self.tx[xid] = ("CANCELLED", state[1])
        print(f"   [{self.name}] Cancel {xid}：解冻 {state[1]}，可用 {self.balance}，冻结 {self.frozen}")


def transfer(xid: str, participants: list[tuple[Account, int]]) -> None:
    """事务协调者：所有参与方 Try 都成功才 Confirm，任何一个失败就全部 Cancel"""
    ok = True
    for acc, amount in participants:
        if not acc.try_(xid, amount):
            ok = False
            break
    if ok:
        for acc, _ in participants:
            acc.confirm(xid)       # 真实框架里 Confirm 失败会一直重试，所以 Confirm 必须幂等
        print("   → 全部 Confirm")
    else:
        for acc, _ in participants:
            acc.cancel(xid)        # 包括没执行 Try 的参与方：它们会走「空回滚」
        print("   → 全部 Cancel")


def title(t: str) -> None:
    print("\n" + "=" * 60 + f"\n{t}\n" + "=" * 60)


if __name__ == "__main__":
    import sys
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    wallet = Account("余额账户", 500)
    coupon = Account("购物金账户", 50)

    title("1) 正常：用 80 元余额 + 20 元购物金买东西")
    transfer("tx-1", [(wallet, 80), (coupon, 20)])

    title("2) 购物金不够：第二个参与方 Try 失败，所有参与方 Cancel")
    transfer("tx-2", [(wallet, 100), (coupon, 999)])

    title("3) Confirm 被重复调用（协调者没收到应答，又发了一次）")
    wallet.confirm("tx-1")

    title("4) 空回滚 + 防悬挂：Try 的请求堵在网络里，协调者超时后先发了 Cancel")
    wallet.cancel("tx-3")          # Cancel 先到：没有 Try 记录
    wallet.try_("tx-3", 60)        # 迟到的 Try：必须拒绝，否则这 60 元会被永远冻结

    print(f"\n最终：余额账户 可用 {wallet.balance} 冻结 {wallet.frozen}；"
          f"购物金账户 可用 {coupon.balance} 冻结 {coupon.frozen}")
