package com.example.layered.service;

import com.example.layered.repository.OrderRepository;
import com.example.layered.repository.ProductRepository;
import com.example.layered.repository.StockRepository;
import org.springframework.stereotype.Service;

/** 演示用：把数据恢复成初始状态 */
@Service
public class AdminService {
    private final ProductRepository products;
    private final StockRepository stock;
    private final OrderRepository orders;
    private final NotificationService notifications;

    public AdminService(ProductRepository products, StockRepository stock, OrderRepository orders,
                        NotificationService notifications) {
        this.products = products;
        this.stock = stock;
        this.orders = orders;
        this.notifications = notifications;
    }

    public void reset() {
        products.reset();
        stock.reset();
        orders.reset();
        notifications.reset();
    }
}
