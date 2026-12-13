package com.example.cqrs;

import java.util.List;
import java.util.Map;

import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

/**
 * 查询端（读的一半）：只读读模型，从不碰事件存储，也从不改任何东西。
 * 因为读模型是提前算好的，这里的代码简单到几乎没有逻辑。
 */
@RestController
public class QueryController {
    private final OrderListProjection orderList;
    private final SalesStatsProjection stats;
    private final Projector projector;

    public QueryController(OrderListProjection orderList, SalesStatsProjection stats, Projector projector) {
        this.orderList = orderList;
        this.stats = stats;
        this.projector = projector;
    }

    @GetMapping("/query/orders")
    public List<Map<String, Object>> orders(@RequestParam(required = false) String userId,
                                            @RequestParam(required = false) String status) {
        return orderList.list(userId, status);
    }

    @GetMapping("/query/orders/{id}")
    public Map<String, Object> order(@PathVariable String id) {
        Map<String, Object> row = orderList.get(id);
        if (row == null) {
            // 注意：可能订单已经下成功了，只是读模型还没追上，所以提示要说清楚
            throw new ApiException(HttpStatus.NOT_FOUND, "读模型里还没有订单 " + id + "（可能还没投影到，稍后再查）");
        }
        return row;
    }

    @GetMapping("/query/stats")
    public Map<String, Object> stats() {
        return stats.view();
    }

    /** 读模型落后写模型多少个事件 */
    @GetMapping("/query/status")
    public Map<String, Object> status() {
        return projector.status();
    }
}
