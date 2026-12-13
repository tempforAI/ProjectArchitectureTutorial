package com.example.layers.web.dto;

import java.util.List;

/** 统一的错误格式：code 给程序判断，message 给人看，fields 列出哪些字段格式不对。 */
public record ErrorResponse(String code, String message, List<String> fields) {
}
