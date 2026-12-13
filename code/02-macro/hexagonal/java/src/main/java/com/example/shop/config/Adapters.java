package com.example.shop.config;

import com.example.shop.application.port.out.OrderRepository;
import com.example.shop.application.port.out.ProductRepository;
import com.example.shop.application.port.out.StockRepository;
import com.example.shop.application.port.out.Transactions;

/** 一组出站适配器：同一种存储技术的四个端口实现，外加演示用的重置方法 */
record Adapters(String storage, ProductRepository products, StockRepository stock, OrderRepository orders,
                Transactions tx, Runnable reset) {}
