package com.example.shop.config;

import com.example.shop.adapter.out.jdbc.JdbcDatabase;
import com.example.shop.adapter.out.jdbc.JdbcOrderRepository;
import com.example.shop.adapter.out.jdbc.JdbcProductRepository;
import com.example.shop.adapter.out.jdbc.JdbcStockRepository;
import com.example.shop.adapter.out.memory.InMemoryDatabase;
import com.example.shop.adapter.out.memory.InMemoryOrderRepository;
import com.example.shop.adapter.out.memory.InMemoryProductRepository;
import com.example.shop.adapter.out.memory.InMemoryStockRepository;
import com.example.shop.adapter.out.sms.ConsoleSmsNotifier;
import com.example.shop.application.PlaceOrderService;
import com.example.shop.application.QueryService;
import com.example.shop.application.port.in.PlaceOrderUseCase;
import com.example.shop.application.port.in.ShopQueries;
import org.springframework.beans.factory.ObjectProvider;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

import javax.sql.DataSource;

/**
 * 组装根（Composition Root）：整个应用里唯一同时认识「端口」和「适配器」的地方。
 * 在这里决定：出站端口插哪个适配器（内存还是数据库），然后把它们交给业务核心。
 * 换存储 = 改一个环境变量 STORAGE，业务核心和 Web 适配器的代码都不动。
 */
@Configuration
class ShopConfig {

    @Bean
    Adapters adapters(@Value("${shop.storage}") String storage, ObjectProvider<DataSource> dataSource) {
        if ("db".equals(storage)) {
            JdbcDatabase db = new JdbcDatabase(dataSource.getObject());
            return new Adapters("db", new JdbcProductRepository(db), new JdbcStockRepository(db),
                    new JdbcOrderRepository(db), db, db::reset);
        }
        InMemoryDatabase db = new InMemoryDatabase();
        return new Adapters("memory", new InMemoryProductRepository(db), new InMemoryStockRepository(db),
                new InMemoryOrderRepository(db), db, db::reset);
    }

    @Bean
    PlaceOrderUseCase placeOrderUseCase(Adapters a) {
        return new PlaceOrderService(a.products(), a.stock(), a.orders(), new ConsoleSmsNotifier(), a.tx());
    }

    @Bean
    ShopQueries shopQueries(Adapters a) {
        return new QueryService(a.products(), a.stock(), a.orders());
    }
}
