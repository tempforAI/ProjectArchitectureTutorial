package com.example.cqrs;

import java.io.IOException;
import java.util.List;
import java.util.Map;

import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;

/** 演示用的管理接口 */
@RestController
public class AdminController {
    private final EventStore store;
    private final Projector projector;

    public AdminController(EventStore store, Projector projector) {
        this.store = store;
        this.projector = projector;
    }

    /** 清空读模型，从第 1 个事件重新回放 */
    @PostMapping("/admin/rebuild")
    public Map<String, Object> rebuild() {
        return projector.rebuild();
    }

    public record Delay(long ms) {}

    /** 调整投影延迟，用来观察最终一致 */
    @PostMapping("/admin/projection-delay")
    public Map<String, Object> delay(@RequestBody Delay d) {
        projector.setDelayMs(d.ms());
        return projector.status();
    }

    /** 看事件存储里的全部事件 */
    @GetMapping("/admin/events")
    public List<StoredEvent> events() {
        return store.readAll();
    }

    /** 清空所有数据，让演示脚本可以反复跑 */
    @PostMapping("/admin/reset")
    public Map<String, Object> reset() throws IOException {
        store.reset();
        projector.resetAll();
        return Map.of("ok", true);
    }

    @GetMapping("/health")
    public Map<String, Object> health() {
        return Map.of("status", "UP");
    }
}
