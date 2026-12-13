package com.example.resilience;

import org.springframework.stereotype.Component;

import java.util.List;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

/**
 * 模拟推荐服务。真实代码里这里是一次 HTTP / RPC 调用，超时用 HTTP 客户端自己的超时参数设置
 * （RestClient / OpenFeign 的 readTimeout）。这里用线程池 + Future.get(超时) 模拟。
 */
@Component
public class RecommendationClient {
    public static final long TIMEOUT_MS = 500;

    public static class DownstreamException extends RuntimeException {
        public DownstreamException(String m) {
            super(m);
        }
    }

    /** 推荐服务的状态：ok 正常 / slow 很慢 / fail 报错 */
    private volatile String mode = "ok";
    private final ExecutorService pool = Executors.newFixedThreadPool(16);

    public List<String> recommend(long productId) throws Exception {
        Future<List<String>> f = pool.submit(() -> {
            if (mode.equals("slow")) Thread.sleep(2000);        // 推荐服务卡住了（比如它的数据库慢查询）
            if (mode.equals("fail")) throw new DownstreamException("推荐服务返回 500");
            return List.of("为你推荐：键帽套装", "为你推荐：腕托", "为你推荐：桌垫");
        });
        try {
            return f.get(TIMEOUT_MS, TimeUnit.MILLISECONDS);   // 最多等 500 毫秒
        } catch (TimeoutException e) {
            f.cancel(true);                                     // 不等了，把那个线程叫停
            throw e;
        } catch (java.util.concurrent.ExecutionException e) {
            throw (Exception) e.getCause();
        }
    }

    public void setMode(String mode) {
        this.mode = mode;
    }
}
