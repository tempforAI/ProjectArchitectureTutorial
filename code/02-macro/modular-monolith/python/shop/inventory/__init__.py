"""库存模块的公开接口。"""


class InsufficientStockError(Exception):
    """库存不足。属于公开接口的一部分，调用方需要捕获它"""


def reserve(product_id: int, quantity: int) -> None:
    """扣减库存。必须在调用方的事务里执行：下单失败时，扣掉的库存会一起回滚"""
    from . import _internal
    _internal.reserve(product_id, quantity)


def stock_levels() -> dict[str, int]:
    from . import _internal
    return _internal.stock_levels()
