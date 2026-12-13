"""
S：单一职责原则（Single Responsibility Principle）
一个类只应该有一个「被修改的理由」。

场景：给订单开电子发票。要算税、要排版、要存档。
运行：python srp.py
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class Line:
    name: str
    amount_cents: int


# ============ 反例：一个类管三件事 ============

class BadInvoice:
    """财务改税率、运营改发票样式、运维改存储位置，都要来改这个类。"""

    def __init__(self) -> None:
        self.disk: list[str] = []

    def tax(self, lines: list[Line]) -> int:                    # 理由 1：税务规则
        return sum(l.amount_cents for l in lines) * 6 // 100

    def render(self, order_id: str, lines: list[Line]) -> str:  # 理由 2：展示样式
        body = "".join(f"{l.name} {l.amount_cents}\n" for l in lines)
        return f"发票 {order_id}\n{body}税额 {self.tax(lines)}"

    def save(self, order_id: str, lines: list[Line]) -> None:   # 理由 3：存储方式
        self.disk.append(f"/invoices/{order_id}.txt => {self.render(order_id, lines)}")


# ============ 正例：三个类，各管一件事 ============

class TaxCalculator:
    """只管算税。财务改规则只改这里。"""

    def __init__(self, rate_percent: int) -> None:
        self.rate_percent = rate_percent

    def tax(self, lines: list[Line]) -> int:
        return sum(l.amount_cents for l in lines) * self.rate_percent // 100


class InvoiceFormatter(Protocol):
    """只管排版。想要 HTML 版发票？再写一个实现即可。"""

    def format(self, order_id: str, lines: list[Line], tax: int) -> str: ...


class TextFormatter:
    def format(self, order_id: str, lines: list[Line], tax: int) -> str:
        body = "".join(f"{l.name} {l.amount_cents}\n" for l in lines)
        return f"发票 {order_id}\n{body}税额 {tax}"


class HtmlFormatter:
    def format(self, order_id: str, lines: list[Line], tax: int) -> str:
        return f"<h1>发票 {order_id}</h1><p>共 {len(lines)} 项，税额 {tax} 分</p>"


class InvoiceArchive:
    """只管存。"""

    def __init__(self) -> None:
        self.stored: list[str] = []

    def store(self, order_id: str, content: str) -> None:
        self.stored.append(f"{order_id} => {content}")


class InvoiceService:
    """把三件事串起来的「流程」。它也只有一个理由被修改：开票流程变了。"""

    def __init__(self, tax: TaxCalculator, formatter: InvoiceFormatter, archive: InvoiceArchive) -> None:
        self.tax, self.formatter, self.archive = tax, formatter, archive

    def issue(self, order_id: str, lines: list[Line]) -> str:
        content = self.formatter.format(order_id, lines, self.tax.tax(lines))
        self.archive.store(order_id, content)
        return content


def check(ok: bool, what: str) -> None:
    assert ok, f"❌ {what}"
    print(f"  ✅ {what}")


if __name__ == "__main__":
    lines = [Line("苹果", 2000), Line("牛奶", 1200)]
    print("反例：算税、排版、存档挤在一个类里")
    bad = BadInvoice()
    bad.save("O1", lines)
    print("  " + bad.disk[0].replace("\n", " | "))
    print("  想把发票改成 HTML？只能改 BadInvoice.render，而它和算税、存档在同一个文件里。")

    print("\n正例：税率、样式、存储各自独立变化")
    tax = TaxCalculator(6)
    check(tax.tax(lines) == 192, "单独测算税：3200 分 × 6% = 192 分")
    archive = InvoiceArchive()
    text = InvoiceService(tax, TextFormatter(), archive).issue("O1", lines)
    html = InvoiceService(tax, HtmlFormatter(), archive).issue("O2", lines)
    check("税额 192" in text and html.startswith("<h1>"), "换 HTML 样式只是换一个 Formatter，算税代码没动")
    check(len(archive.stored) == 2, "两张发票都已存档")
