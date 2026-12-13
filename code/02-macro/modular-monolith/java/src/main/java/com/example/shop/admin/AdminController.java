package com.example.shop.admin;

import org.springframework.context.ApplicationEventPublisher;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.modulith.events.IncompleteEventPublications;
import org.springframework.web.bind.annotation.*;

import java.util.List;
import java.util.Map;

/** 演示用的管理接口。真实项目里，这类接口要有权限控制，或者干脆只在运维后台里提供 */
@RestController
@RequestMapping("/admin")
class AdminController {
    private final ApplicationEventPublisher events;
    private final JdbcTemplate jdbc;
    private final IncompleteEventPublications incomplete;

    AdminController(ApplicationEventPublisher events, JdbcTemplate jdbc, IncompleteEventPublications incomplete) {
        this.events = events;
        this.jdbc = jdbc;
        this.incomplete = incomplete;
    }

    @PostMapping("/reset")
    Map<String, Object> reset() {
        jdbc.update("DELETE FROM event_publication");
        events.publishEvent(new ResetRequested());
        return Map.of("message", "数据已重置");
    }

    /**
     * 查看「还没被成功处理」的事件。Spring Modulith 在发布事件时，会给每个监听器在 event_publication 表里记一行；
     * 监听器成功执行完，这一行才会被标记为完成。所以监听器抛异常了，事件不会丢。
     */
    @GetMapping("/events/incomplete")
    List<Map<String, Object>> incompleteEvents() {
        return jdbc.queryForList("SELECT listener_id AS \"listener\", event_type AS \"eventType\" "
                + "FROM event_publication WHERE completion_date IS NULL");
    }

    /** 把失败的事件重新投递一次（真实项目里可以做成定时任务，或者配置重启时自动重发） */
    @PostMapping("/events/resubmit")
    Map<String, Object> resubmit() {
        int before = incompleteEvents().size();
        incomplete.resubmitIncompletePublications(p -> true);
        return Map.of("resubmitted", before);
    }
}
