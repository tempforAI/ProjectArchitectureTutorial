package com.example.cqrs;

import java.util.Map;

/** 聚合根「决定」要产生的事件，还没存进去，所以没有序号和版本号 */
public record NewEvent(String type, Map<String, Object> data) {
}
