package com.example.layers.anemic;

import java.util.ArrayList;
import java.util.List;

/**
 * 贫血模型：只有字段和 getter/setter，像一个装数据的袋子。
 * 任何拿到它的人都能 setTotalCents(-1)，也能往 getLines() 里塞第 100 行，
 * 规则守不守得住，全看每个 Service 有没有记得检查。
 */
public class AnemicOrder {
    private Long id;
    private String status;
    private long totalCents;
    private List<AnemicOrderLine> lines = new ArrayList<>();

    public Long getId() { return id; }
    public void setId(Long id) { this.id = id; }
    public String getStatus() { return status; }
    public void setStatus(String status) { this.status = status; }
    public long getTotalCents() { return totalCents; }
    public void setTotalCents(long totalCents) { this.totalCents = totalCents; }
    public List<AnemicOrderLine> getLines() { return lines; }
    public void setLines(List<AnemicOrderLine> lines) { this.lines = lines; }
}
