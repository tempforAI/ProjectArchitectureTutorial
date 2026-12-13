package com.example.layers.web.dto;

import jakarta.validation.Valid;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotEmpty;
import jakarta.validation.constraints.Size;

import java.util.List;

/**
 * 请求 DTO：只描述「这个接口收什么样的 JSON」，只做格式校验。
 *
 * 格式校验 = 不看数据库、不看别的字段就能判断的事：非空、范围、长度。
 * 「同款合并后超过 99」「总额超过 5 万」这种要算一算才知道的，是业务规则，归 Order 管。
 */
public record PlaceOrderRequest(
        @NotEmpty(message = "至少选一件商品")
        @Size(max = 20, message = "一次最多 20 行")
        List<@Valid Item> items) {

    public record Item(
            @NotBlank(message = "sku 不能为空")
            String sku,
            @Min(value = 1, message = "数量至少为 1")
            @Max(value = 99, message = "单行数量最多 99")
            int quantity) {
    }
}
