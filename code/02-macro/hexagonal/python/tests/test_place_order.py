"""
同一组用例测试，分别插上「内存适配器」和「SQLite 适配器」各跑一遍。
两边都通过，说明业务核心不依赖具体存储，适配器可以随便换。也没有启动任何 Web 服务器。
"""
import pytest

from shop.adapters import memory, sqlite
from shop.application import Item, PlaceOrderService
from shop.domain import DomainError, Kind


class RecordingNotifier:
    """测试用的通知适配器：不发短信，只记下来"""

    def __init__(self):
        self.sent = []

    def order_placed(self, order):
        self.sent.append(order)


def make_memory():
    db = memory.InMemoryDatabase()
    return db, memory.InMemoryProductRepository(db), memory.InMemoryStockRepository(db), memory.InMemoryOrderRepository(db)


def make_sqlite():
    db = sqlite.SqliteDatabase(":memory:")
    return db, sqlite.SqliteProductRepository(db), sqlite.SqliteStockRepository(db), sqlite.SqliteOrderRepository(db)


@pytest.fixture(params=[make_memory, make_sqlite], ids=["内存适配器", "SQLite 适配器"])
def shop(request):
    db, products, stock, orders = request.param()
    sms = RecordingNotifier()
    return PlaceOrderService(products, stock, orders, sms, tx=db), stock, orders, sms


def test_下单成功_扣库存_保存订单_发通知(shop):
    service, stock, orders, sms = shop
    order = service.place_order("u1", [Item(1, 2)])
    assert (order.id, order.total) == (1, 568)
    assert stock.quantity_of(1) == 8
    assert orders.find_by_id(1).total == 568
    assert len(sms.sent) == 1


def test_库存不足_整单回滚_不发通知(shop):
    service, stock, orders, sms = shop
    with pytest.raises(DomainError) as e:
        service.place_order("u2", [Item(2, 1), Item(3, 5)])
    assert str(e.value) == "库存不足：显示器 只剩 2 件"
    assert stock.quantity_of(2) == 5          # 鼠标扣过 1 件，但被回滚了
    assert orders.find_by_id(1) is None
    assert sms.sent == []


def test_商品不存在(shop):
    service, *_ = shop
    with pytest.raises(DomainError) as e:
        service.place_order("u3", [Item(99, 1)])
    assert e.value.kind is Kind.NOT_FOUND
