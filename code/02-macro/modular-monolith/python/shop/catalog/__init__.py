"""
商品目录模块的「公开接口」。别的模块只能用这里导出的名字。
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class ProductView:
    """对外只暴露这几个字段；表结构怎么变，都不影响别的模块"""
    id: int
    name: str
    price: int


def find_product(product_id: int) -> ProductView | None:
    from . import _internal          # 延迟导入：公开接口转发给内部实现
    return _internal.find_product(product_id)


def list_products() -> list[ProductView]:
    from . import _internal
    return _internal.list_products()
