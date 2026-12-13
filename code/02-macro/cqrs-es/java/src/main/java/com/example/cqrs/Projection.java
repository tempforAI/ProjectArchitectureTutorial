package com.example.cqrs;

/**
 * 投影：把事件流「翻译」成某一种读模型。
 * 一个系统可以有很多个投影，每个都为一种查询需求量身定做，互不干扰。
 */
public interface Projection {
    String name();

    /** 清空读模型，重建前调用 */
    void reset();

    /** 处理一个事件。投影只「记账」，绝不拒绝事件 */
    void apply(StoredEvent e);
}
