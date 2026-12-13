"""
模板方法（Template Method）：不同报表导出

痛点：每种报表都要「查数据 → 过滤 → 写表头 → 逐行写 → 写汇总」，步骤一样，只有个别步骤不同。
      复制粘贴五份，修一个 bug 要改五处。
做法：父类把「流程骨架」写在 export() 里，子类只填其中几个「空」。

运行：python template_method.py
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass(frozen=True)
class Row:
    sku: str
    name: str
    value: int


class ReportExporter(ABC):
    def export(self) -> str:
        """模板方法：流程固定。Python 没有 final 关键字，靠约定：子类不要覆盖它。"""
        rows = [r for r in self.fetch_rows() if self.include(r)]
        lines = [self.header()] + [self.format_row(r) for r in rows] + [self.footer(rows)]
        return "\n".join(lines)

    @abstractmethod
    def fetch_rows(self) -> list[Row]: ...       # 必填：数据从哪来

    @abstractmethod
    def header(self) -> str: ...                 # 必填：表头

    @abstractmethod
    def format_row(self, r: Row) -> str: ...     # 必填：每一行怎么写

    def include(self, r: Row) -> bool:           # 钩子：默认全部保留
        return True

    def footer(self, rows: list[Row]) -> str:    # 钩子：默认汇总行
        return f"共 {len(rows)} 行"


class SalesCsvReport(ReportExporter):
    def fetch_rows(self) -> list[Row]:
        return [Row("SKU-1", "苹果", 12800), Row("SKU-2", "牛奶", 0), Row("SKU-3", "面包", 4500)]

    def header(self) -> str:
        return "sku,name,sales_cents"

    def format_row(self, r: Row) -> str:
        return f"{r.sku},{r.name},{r.value}"

    def include(self, r: Row) -> bool:           # 只导出有销量的
        return r.value > 0

    def footer(self, rows: list[Row]) -> str:
        return f"total,{sum(r.value for r in rows)}"


class LowStockMarkdownReport(ReportExporter):
    def fetch_rows(self) -> list[Row]:
        return [Row("SKU-2", "牛奶", 3), Row("SKU-9", "鸡蛋", 1)]

    def header(self) -> str:
        return "| SKU | 商品 | 剩余库存 |\n| --- | --- | --- |"

    def format_row(self, r: Row) -> str:
        return f"| {r.sku} | {r.name} | {r.value} |"


def main() -> None:
    csv, md = SalesCsvReport().export(), LowStockMarkdownReport().export()
    print("\n".join("    " + l for l in csv.splitlines()))
    print()
    print("\n".join("    " + l for l in md.splitlines()))
    assert "牛奶" not in csv and csv.endswith("total,17300")
    assert md.endswith("共 2 行")
    print("\n  ✅ 销售日报用钩子过滤掉了零销量，并自定义了汇总行；库存报表直接用默认汇总")


if __name__ == "__main__":
    main()
