package com.example.order.infrastructure;

import com.example.order.application.EventPublisher;
import com.example.order.domain.DomainEvent;

import java.util.ArrayList;
import java.util.List;

/** 把事件打印出来并记下，演示和测试用。真实项目里换成 Spring 事件或消息队列。 */
public class RecordingEventPublisher implements EventPublisher {

    public final List<DomainEvent> published = new ArrayList<>();
    private final boolean print;

    public RecordingEventPublisher(boolean print) {
        this.print = print;
    }

    @Override
    public void publish(List<DomainEvent> events) {
        published.addAll(events);
        if (print) {
            events.forEach(e -> System.out.println("    📣 事件：" + e));
        }
    }
}
