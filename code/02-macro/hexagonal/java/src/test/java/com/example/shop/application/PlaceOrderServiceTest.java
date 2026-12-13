package com.example.shop.application;

import com.example.shop.adapter.out.jdbc.JdbcDatabase;
import com.example.shop.adapter.out.jdbc.JdbcOrderRepository;
import com.example.shop.adapter.out.jdbc.JdbcProductRepository;
import com.example.shop.adapter.out.jdbc.JdbcStockRepository;
import com.example.shop.adapter.out.memory.InMemoryDatabase;
import com.example.shop.adapter.out.memory.InMemoryOrderRepository;
import com.example.shop.adapter.out.memory.InMemoryProductRepository;
import com.example.shop.adapter.out.memory.InMemoryStockRepository;
import com.example.shop.application.port.in.PlaceOrderUseCase.Item;
import com.example.shop.application.port.out.Notifier;
import com.example.shop.application.port.out.OrderRepository;
import com.example.shop.application.port.out.StockRepository;
import com.example.shop.domain.DomainException;
import com.example.shop.domain.Order;
import org.h2.jdbcx.JdbcDataSource;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.Arguments;
import org.junit.jupiter.params.provider.MethodSource;

import java.util.ArrayList;
import java.util.List;
import java.util.UUID;
import java.util.function.Supplier;
import java.util.stream.Stream;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * 同一组用例测试，分别插上「内存适配器」和「H2 数据库适配器」各跑一遍。
 * 两边都通过，说明：业务核心不依赖具体存储，适配器可以随便换。
 * 注意这里也没有启动 Spring：业务核心就是普通的 Java 对象。
 */
class PlaceOrderServiceTest {

    /** 测试用的通知适配器：不发短信，只记下来 */
    static class RecordingNotifier implements Notifier {
        final List<Order> sent = new ArrayList<>();

        @Override
        public void orderPlaced(Order order) {
            sent.add(order);
        }
    }

    record Fixture(PlaceOrderService service, StockRepository stock, OrderRepository orders, RecordingNotifier sms) {}

    static Stream<Arguments> adapters() {
        Supplier<Fixture> memory = () -> {
            InMemoryDatabase db = new InMemoryDatabase();
            return fixture(new InMemoryProductRepository(db), new InMemoryStockRepository(db),
                    new InMemoryOrderRepository(db), db);
        };
        Supplier<Fixture> h2 = () -> {
            JdbcDataSource ds = new JdbcDataSource();   // 每个测试一个全新的内存 H2 库
            ds.setURL("jdbc:h2:mem:" + UUID.randomUUID() + ";DB_CLOSE_DELAY=-1");
            JdbcDatabase db = new JdbcDatabase(ds);
            return fixture(new JdbcProductRepository(db), new JdbcStockRepository(db), new JdbcOrderRepository(db), db);
        };
        return Stream.of(Arguments.of("内存适配器", memory), Arguments.of("H2 数据库适配器", h2));
    }

    static Fixture fixture(com.example.shop.application.port.out.ProductRepository p, StockRepository s,
                           OrderRepository o, com.example.shop.application.port.out.Transactions tx) {
        RecordingNotifier sms = new RecordingNotifier();
        return new Fixture(new PlaceOrderService(p, s, o, sms, tx), s, o, sms);
    }

    @ParameterizedTest(name = "{0}")
    @MethodSource("adapters")
    void 下单成功_扣库存_保存订单_发通知(String name, Supplier<Fixture> make) {
        Fixture f = make.get();
        Order order = f.service().placeOrder("u1", List.of(new Item(1, 2)));
        assertEquals(1L, order.id());
        assertEquals(568, order.total());
        assertEquals(8, f.stock().quantityOf(1));
        assertEquals(568, f.orders().findById(1).orElseThrow().total());
        assertEquals(1, f.sms().sent.size());
    }

    @ParameterizedTest(name = "{0}")
    @MethodSource("adapters")
    void 库存不足_整单回滚_不发通知(String name, Supplier<Fixture> make) {
        Fixture f = make.get();
        DomainException e = assertThrows(DomainException.class,
                () -> f.service().placeOrder("u2", List.of(new Item(2, 1), new Item(3, 5))));
        assertEquals("库存不足：显示器 只剩 2 件", e.getMessage());
        assertEquals(5, f.stock().quantityOf(2));      // 鼠标已经扣了 1 件，但被回滚了
        assertTrue(f.orders().findById(1).isEmpty());
        assertTrue(f.sms().sent.isEmpty());
    }

    @ParameterizedTest(name = "{0}")
    @MethodSource("adapters")
    void 商品不存在(String name, Supplier<Fixture> make) {
        DomainException e = assertThrows(DomainException.class,
                () -> make.get().service().placeOrder("u3", List.of(new Item(99, 1))));
        assertEquals(DomainException.Kind.NOT_FOUND, e.kind());
    }
}
