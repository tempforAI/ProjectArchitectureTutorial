"""
责任链（Chain of Responsibility）：下单校验链

痛点：下单前要过 参数 → 黑名单 → 库存 → 限购 → 风控 好几道检查。全写在一个函数里，几十个 if-return；
      想调整顺序、想临时加一道检查，都要改这个大函数。
做法：每道检查是一个处理者，排成一条链；每个处理者决定放行给下一个，还是直接拒绝。

运行：python chain.py
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable


@dataclass(frozen=True)
class OrderRequest:
    user_id: str
    sku: str
    quantity: int
    ip: str


@dataclass(frozen=True)
class CheckResult:
    passed: bool
    reason: str = "通过"


OK = CheckResult(True)


class Handler:
    """一道检查。用 then() 把下一个处理者挂上去，形成链。"""
    name = "?"

    def __init__(self) -> None:
        self._next: Handler | None = None

    def then(self, nxt: Handler) -> Handler:
        self._next = nxt
        return nxt

    def handle(self, req: OrderRequest, trace: list[str]) -> CheckResult:
        trace.append(self.name)
        result = self.check(req)
        if not result.passed or self._next is None:
            return result
        return self._next.handle(req, trace)

    def check(self, req: OrderRequest) -> CheckResult:
        raise NotImplementedError


class ParamCheck(Handler):
    name = "参数"

    def check(self, r: OrderRequest) -> CheckResult:
        return CheckResult(False, "购买数量必须大于 0") if r.quantity <= 0 else OK


class BlacklistCheck(Handler):
    name = "黑名单"

    def __init__(self, blacklist: set[str]) -> None:
        super().__init__()
        self.blacklist = blacklist

    def check(self, r: OrderRequest) -> CheckResult:
        return CheckResult(False, "账号存在风险，暂不能下单") if r.user_id in self.blacklist else OK


class StockCheck(Handler):
    name = "库存"

    def __init__(self, stock: dict[str, int]) -> None:
        super().__init__()
        self.stock = stock

    def check(self, r: OrderRequest) -> CheckResult:
        return CheckResult(False, "库存不足") if self.stock.get(r.sku, 0) < r.quantity else OK


class PurchaseLimitCheck(Handler):
    name = "限购"

    def __init__(self, limit: int) -> None:
        super().__init__()
        self.limit = limit

    def check(self, r: OrderRequest) -> CheckResult:
        return CheckResult(False, f"每人限购 {self.limit} 件") if r.quantity > self.limit else OK


class FuncCheck(Handler):
    """Python 里也可以用一个函数快速做出一个处理者"""

    def __init__(self, name: str, fn: Callable[[OrderRequest], CheckResult]) -> None:
        super().__init__()
        self.name, self.fn = name, fn

    def check(self, r: OrderRequest) -> CheckResult:
        return self.fn(r)


def default_chain() -> Handler:
    head = ParamCheck()
    head.then(BlacklistCheck({"bad-guy"})).then(StockCheck({"SKU-1": 100, "SKU-2": 1})).then(PurchaseLimitCheck(5))
    return head


def run(head: Handler, req: OrderRequest) -> CheckResult:
    trace: list[str] = []
    r = head.handle(req, trace)
    verdict = "通过" if r.passed else f"拒绝：{r.reason}"
    print(f"  {req.user_id} 买 {req.sku} × {req.quantity}：经过 {' → '.join(trace)} → {verdict}")
    return r


def main() -> None:
    head = default_chain()
    assert run(head, OrderRequest("u1", "SKU-1", 2, "1.1.1.1")).passed
    assert not run(head, OrderRequest("bad-guy", "SKU-1", 1, "6.6.6.6")).passed
    assert run(head, OrderRequest("u1", "SKU-2", 3, "1.1.1.1")).reason == "库存不足"
    assert "限购" in run(head, OrderRequest("u1", "SKU-1", 9, "1.1.1.1")).reason
    print("  ✅ 每道检查各管一件事，被拒绝后后面的检查不再执行")

    print("\n  双十一临时加一道「IP 限流」，插在第二位：")
    head2 = ParamCheck()
    head2.then(FuncCheck("IP 限流", lambda r: CheckResult(False, "请求太频繁") if r.ip.startswith("6.6.") else OK)) \
        .then(StockCheck({"SKU-1": 100}))
    assert not run(head2, OrderRequest("u9", "SKU-1", 1, "6.6.0.1")).passed
    print("  ✅ 新检查插进链里，其他检查代码没动")


if __name__ == "__main__":
    main()
