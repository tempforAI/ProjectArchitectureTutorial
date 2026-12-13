package com.example.inventory;

import java.util.Map;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicInteger;

import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

/**
 * v5 新增：故障注入（混沌工程的最小版本）。让库存服务「变慢」或「直接报错」，
 * 用来演示上游的熔断和降级。只为演示，生产环境不要留这种接口。
 */
@RestController
public class Chaos {
    private final AtomicInteger latencyMs = new AtomicInteger(0);
    private final AtomicBoolean fail = new AtomicBoolean(false);

    @PostMapping("/chaos")
    public Map<String, Object> set(@RequestParam(defaultValue = "0") int latencyMs,
                                   @RequestParam(defaultValue = "false") boolean fail) {
        this.latencyMs.set(latencyMs);
        this.fail.set(fail);
        return Map.of("latencyMs", latencyMs, "fail", fail);
    }

    /** 每个库存接口开头调用一次 */
    public void apply() {
        int ms = latencyMs.get();
        if (ms > 0) {
            try {
                Thread.sleep(ms);
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            }
        }
        if (fail.get()) {
            throw new ApiException(HttpStatus.INTERNAL_SERVER_ERROR, "模拟故障：库存服务出错");
        }
    }
}
