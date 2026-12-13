package com.example.order.client;

import java.util.Map;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Component;
import org.springframework.web.client.HttpClientErrorException;
import org.springframework.web.client.RestClient;

import com.example.order.common.ApiException;

/** 调库存服务扣减和释放。两个接口都以订单号做幂等，所以超时后可以放心重试 */
@Component
public class InventoryClient {
    private final RestClient http;

    public InventoryClient(@Qualifier("inventoryHttp") RestClient http) {
        this.http = http;
    }

    public void deduct(long orderId, long productId, int quantity) {
        try {
            http.post().uri("/inventory/deduct").body(Map.of("orderId", orderId, "productId", productId,
                    "quantity", quantity)).retrieve().toBodilessEntity();
        } catch (HttpClientErrorException.Conflict e) {
            // 对方明确说「不行」（库存不足、订单已取消）：业务失败，不是故障
            Map<?, ?> err = e.getResponseBodyAs(Map.class);
            throw new ApiException(HttpStatus.CONFLICT, err == null ? "库存不足" : String.valueOf(err.get("error")));
        } catch (Exception e) {
            throw new RemoteCallException("库存服务暂时不可用", e);
        }
    }

    /** 补偿：把这个订单扣掉的库存还回去。失败了也只能记日志、交给对账任务，所以这里不往外抛 */
    public String release(long orderId, long productId, int quantity) {
        try {
            Map<?, ?> b = http.post().uri("/inventory/release").body(Map.of("orderId", orderId,
                    "productId", productId, "quantity", quantity)).retrieve().body(Map.class);
            return b == null ? "UNKNOWN" : String.valueOf(b.get("result"));
        } catch (Exception e) {
            return "FAILED（需要对账任务兜底）";
        }
    }
}
