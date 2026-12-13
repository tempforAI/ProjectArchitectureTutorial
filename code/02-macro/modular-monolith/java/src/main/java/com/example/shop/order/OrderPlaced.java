package com.example.shop.order;

/**
 * 领域事件：「订单已创建」。这是 order 模块对外公开的「广播」。
 * order 只负责说「发生了什么」，不关心谁在听、听到以后做什么（发短信、加积分、通知仓库……）。
 */
public record OrderPlaced(long orderId, String userId, int total) {}
