package com.example.shop.admin;

/**
 * 演示用事件：「请把数据恢复成初始状态」。
 * admin 模块不去改别人的表，而是广播这个事件，由每个模块自己重置自己的数据：这也是模块化的思路。
 */
public record ResetRequested() {}
