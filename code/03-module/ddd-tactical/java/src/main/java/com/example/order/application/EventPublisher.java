package com.example.order.application;

import com.example.order.domain.DomainEvent;

import java.util.List;

/** 发布领域事件的出口。Spring 项目里可以用 ApplicationEventPublisher 或消息队列实现它。 */
public interface EventPublisher {
    void publish(List<DomainEvent> events);
}
