package com.example.layers.application;

import java.util.List;

/**
 * 应用层自己的入参。为什么不直接收 web 层的 PlaceOrderRequest？
 * 因为下单这个用例将来可能被消息队列、定时任务、命令行调用，
 * 它们都没有 HTTP 请求体。应用层只认这个和协议无关的命令对象。
 */
public record PlaceOrderCommand(List<Item> items) {
    public record Item(String sku, int quantity) {
    }
}
