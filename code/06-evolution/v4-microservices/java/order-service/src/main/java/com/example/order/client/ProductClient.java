package com.example.order.client;

import java.math.BigDecimal;
import java.util.Map;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Component;
import org.springframework.web.client.HttpClientErrorException;
import org.springframework.web.client.RestClient;

import com.example.order.common.ApiException;

/** 调商品服务拿价格和名称 */
@Component
public class ProductClient {
    public record ProductInfo(long id, String name, BigDecimal price) {
    }

    private final RestClient http;

    public ProductClient(@Qualifier("productHttp") RestClient http) {
        this.http = http;
    }

    public ProductInfo get(long productId) {
        try {
            Map<?, ?> b = http.get().uri("/products/{id}?withStock=false", productId).retrieve().body(Map.class);
            return new ProductInfo(((Number) b.get("id")).longValue(), (String) b.get("name"),
                    new BigDecimal(b.get("price").toString()));
        } catch (HttpClientErrorException.NotFound e) {
            throw new ApiException(HttpStatus.NOT_FOUND, "商品不存在");
        } catch (Exception e) {
            throw new RemoteCallException("商品服务暂时不可用", e);
        }
    }
}
