"""
第 4 章第 1 节视频：Redis（约 2.5 分钟）

运行：python ch04_01_redis.py ../ch04-01-redis.mp4
"""
from __future__ import annotations

import random
import sys

from engine import (AMBER, BLUE, FG, GREEN, MUTED, PANEL, PURPLE, RED, TEAL, Beat, Canvas, along, ease,
                    render, seg)

# 三个主角的位置：应用（厨师）、Redis（备菜台）、数据库（仓库）
APP = (190, 330)
REDIS = (640, 330)
DB = (1090, 330)


def actors(c: Canvas, a: float = 1.0, redis_label: str = "Redis", db_color=TEAL) -> None:
    c.box(*APP, 230, 110, "应用", BLUE, a, size=30, sub="厨师")
    c.box(*REDIS, 230, 110, redis_label, RED, a, size=30, sub="备菜台 · 内存")
    c.box(*DB, 230, 110, "数据库", db_color, a, size=30, sub="仓库 · 硬盘")


# ---------- 1. 片头 + 比喻 ----------
def b_intro(c: Canvas, p: float) -> None:
    c.text(640, 120, "4.1  Redis", 56, FG, alpha=ease(seg(p, 0, 0.15)))
    c.text(640, 180, "缓存 · 计数器 · 分布式锁 · 排行榜", 26, MUTED, alpha=ease(seg(p, 0.05, 0.2)))
    c.box(*APP, 230, 110, "应用", BLUE, ease(seg(p, 0.25, 0.4)), size=30, sub="厨师")
    c.box(*DB, 230, 110, "数据库", TEAL, ease(seg(p, 0.35, 0.5)), size=30, sub="仓库 · 什么都有 · 慢")
    c.box(*REDIS, 230, 110, "Redis", RED, ease(seg(p, 0.6, 0.75)), size=30, sub="备菜台 · 常用的 · 快")
    c.line(APP[0] + 120, APP[1], REDIS[0] - 120, REDIS[1], MUTED, 3, seg(p, 0.75, 0.85))
    c.line(REDIS[0] + 120, REDIS[1], DB[0] - 120, DB[1], MUTED, 3, seg(p, 0.8, 0.9), dash=True)
    c.text(640, 470, "伸手就拿 vs 下楼翻找", 30, AMBER, alpha=ease(seg(p, 0.85, 1)))


# ---------- 2. 为什么快 ----------
def b_fast(c: Canvas, p: float) -> None:
    c.title("为什么快？数据在内存里", 1.0)
    rows = [("一次 Redis 查询", 0.06, "约 0.1~1 毫秒", RED), ("一次数据库查询", 0.6, "约 1~10 毫秒", TEAL)]
    for i, (n, w, t, col) in enumerate(rows):
        y = 220 + i * 100
        a = ease(seg(p, 0.05 + i * 0.15, 0.15 + i * 0.15))
        c.text(330, y, n, 28, FG, anchor="rm", alpha=a)
        c.bar(360, y, 800 * w, 50, seg(p, 0.1 + i * 0.15, 0.35 + i * 0.15), col)
        c.text(360 + 800 * w + 20, y, t, 24, MUTED, anchor="lm", alpha=ease(seg(p, 0.3 + i * 0.15, 0.4 + i * 0.15)))
    c.text(640, 410, "通常快 10 倍左右", 36, GREEN, alpha=ease(seg(p, 0.5, 0.6)))
    a = ease(seg(p, 0.65, 0.85))
    c.rect(240, 470, 1040, 560, color=PANEL) if a > 0 else None
    c.text(640, 515, "代价：内存贵、放不下所有数据、断电可能丢数据", 26, AMBER, alpha=a)


# ---------- 3. 何时引入 ----------
YES = ["数据库读压力大，热点数据被反复读", "多台服务器要共享登录状态", "高频计数、排行榜", "跨服务器加锁、限流、秒杀"]
NO = ["流量很小，数据库扛得住", "数据必须强一致（如余额）", "一台机器的本地缓存就够", "慢的原因是 SQL 没加索引"]


def b_when(c: Canvas, p: float) -> None:
    c.title("什么时候该引入 Redis？", 1.0)
    c.text(330, 150, "该引入", 30, GREEN, alpha=ease(seg(p, 0, 0.08)))
    c.text(950, 150, "先别急", 30, RED, alpha=ease(seg(p, 0.5, 0.58)))
    for i, s in enumerate(YES):
        a = ease(seg(p, 0.05 + i * 0.1, 0.13 + i * 0.1))
        y = 225 + i * 85
        c.check(90, y, True, a, 30)
        c.text(120, y, s, 24, FG, anchor="lm", alpha=a)
    for i, s in enumerate(NO):
        a = ease(seg(p, 0.55 + i * 0.1, 0.63 + i * 0.1))
        y = 225 + i * 85
        c.check(710, y, False, a, 30)
        c.text(740, y, s, 24, FG, anchor="lm", alpha=a)


# ---------- 4. Cache-Aside 读 ----------
def b_read(c: Canvas, p: float) -> None:
    c.title("读：旁路缓存（Cache-Aside）", 1.0)
    actors(c)
    top = APP[1] - 20
    # 第一次：没命中
    p1 = seg(p, 0.05, 0.55)
    path1 = [(APP[0] + 115, top), (REDIS[0] - 115, top)]
    if 0 < p1 < 1:
        if p1 < 0.25:
            c.dot(*along(path1, p1 / 0.25), color=AMBER)
        elif p1 < 0.35:
            c.text(REDIS[0], REDIS[1] - 95, "没命中", 26, RED)
            c.dot(REDIS[0] - 115, top, color=AMBER)
        elif p1 < 0.6:
            c.text(REDIS[0], REDIS[1] - 95, "没命中", 26, RED)
            c.dot(*along([(APP[0] + 115, top), (APP[0] + 115, top - 120), (DB[0] - 115, top - 120), (DB[0] - 115, top)],
                         (p1 - 0.35) / 0.25), color=AMBER)
        elif p1 < 0.8:
            c.text(DB[0], DB[1] - 95, "查到了（200 毫秒）", 24, TEAL)
            c.dot(*along([(DB[0] - 115, top + 40), (REDIS[0] + 115, top + 40)], (p1 - 0.6) / 0.2), color=GREEN)
        else:
            c.text(REDIS[0], REDIS[1] + 90, "写回缓存（设过期时间）", 24, GREEN)
            c.dot(*along([(REDIS[0] - 115, top + 40), (APP[0] + 115, top + 40)], (p1 - 0.8) / 0.2), color=GREEN)
    if p1 >= 1:
        c.text(REDIS[0], REDIS[1] + 90, "已缓存", 24, GREEN)
    # 第二次：命中
    p2 = seg(p, 0.6, 0.85)
    if 0 < p2 < 1:
        c.dot(*along([(APP[0] + 115, top), (REDIS[0] - 115, top), (REDIS[0] - 115, top + 40), (APP[0] + 115, top + 40)],
                     p2), color=GREEN)
        if p2 > 0.45:
            c.text(REDIS[0], REDIS[1] - 95, "命中！", 28, GREEN)
    c.text(640, 560, "第一次：Redis → 数据库 → 写回 Redis      第二次：直接命中，不到 1 毫秒", 24, MUTED,
           alpha=ease(seg(p, 0.85, 1)))


# ---------- 5. 写的顺序 ----------
def b_write(c: Canvas, p: float) -> None:
    c.title("写：先改数据库，再删缓存", 1.0)
    a = ease(seg(p, 0, 0.15))
    c.box(640, 200, 760, 90, "① 改数据库   →   ② 删缓存", GREEN, a, size=32)
    c.check(1060, 200, True, ease(seg(p, 0.1, 0.2)), 36)
    b = seg(p, 0.3, 0.9)
    c.text(640, 320, "如果反过来：先删缓存，再改数据库", 28, RED, alpha=ease(seg(b, 0, 0.15)))
    c.rect(170, 360, 1110, 540, color=PANEL) if b > 0 else None
    steps = [("请求 A", "删了缓存，正在慢慢改数据库……", AMBER),
             ("请求 B", "缓存没了 → 读到数据库里的旧价格 → 放回缓存", BLUE),
             ("结果", "数据库是新价格，缓存里一直是旧价格", RED)]
    for i, (who, what, col) in enumerate(steps):
        ai = ease(seg(b, 0.15 + i * 0.25, 0.3 + i * 0.25))
        y = 400 + i * 52
        c.text(210, y, who, 24, col, anchor="lm", alpha=ai)
        c.text(330, y, what, 24, FG, anchor="lm", alpha=ai)


# ---------- 6. 穿透 ----------
def b_penetration(c: Canvas, p: float) -> None:
    c.title("问题一：缓存穿透", 1.0)
    actors(c)
    c.text(640, 150, "一直查「不存在」的数据，比如商品 999", 26, MUTED)
    top = APP[1] - 20
    full = [(APP[0] + 115, top), (APP[0] + 115, top - 120), (DB[0] - 115, top - 120), (DB[0] - 115, top)]
    # 前半段：每次都穿过 Redis 打到数据库
    pa = seg(p, 0.05, 0.5)
    for k in range(3):
        q = clamp_local((pa - k * 0.25) / 0.5)
        if 0 < q < 1:
            c.dot(*along(full, q), color=RED)
    if 0.1 < pa < 1:
        c.text(DB[0], DB[1] + 90, "每次都查数据库", 24, RED)
    # 后半段：缓存空值，被 Redis 挡住
    pb = seg(p, 0.55, 0.95)
    if pb > 0:
        c.box(REDIS[0], REDIS[1] + 120, 300, 56, "999 → 「不存在」(60 秒)", GREEN, ease(seg(pb, 0, 0.2)), size=20)
    for k in range(3):
        q = clamp_local((pb - 0.2 - k * 0.2) / 0.4)
        if 0 < q < 1:
            x, y = along([(APP[0] + 115, top), (REDIS[0] - 115, top), (APP[0] + 115, top + 40)], q)
            c.dot(x, y, color=GREEN)
    c.text(640, 590, "办法：把「查不到」也缓存一会儿，或用布隆过滤器提前拦住", 26, AMBER, alpha=ease(seg(p, 0.85, 1)))


def clamp_local(x: float) -> float:
    return max(0.0, min(1.0, x))


# ---------- 7. 击穿 ----------
random.seed(7)
RUSH = [(random.uniform(-40, 40), random.uniform(0, 0.35)) for _ in range(26)]


def b_breakdown(c: Canvas, p: float) -> None:
    c.title("问题二：缓存击穿", 1.0)
    actors(c)
    c.text(640, 150, "一个热门数据刚好过期，成百上千个请求同时冲向数据库", 26, MUTED)
    top = APP[1]
    # 前半：不加锁，所有点冲向数据库
    pa = seg(p, 0.03, 0.45)
    if 0 < pa < 1:
        for dy, delay in RUSH:
            q = clamp_local((pa - delay) / 0.6)
            if 0 < q < 1:
                c.dot(*along([(APP[0] + 115, top + dy), (REDIS[0], top - 140 + dy * 0.3), (DB[0] - 115, top + dy)], q),
                      r=7, color=RED)
        c.text(DB[0], DB[1] + 95, f"数据库查询 {int(100 * clamp_local(pa / 0.9))} 次", 26, RED)
    # 后半：加互斥锁，只有一个点去数据库，其他点在 Redis 前等
    pb = seg(p, 0.5, 0.92)
    if pb > 0:
        c.box(REDIS[0], REDIS[1] - 100, 180, 48, "互斥锁", AMBER, ease(seg(pb, 0, 0.15)), size=22)
        q = clamp_local((pb - 0.1) / 0.5)
        c.dot(*along([(APP[0] + 115, top), (REDIS[0], top - 140), (DB[0] - 115, top)], q), r=9, color=AMBER)
        for i, (dy, _) in enumerate(RUSH[:12]):
            wait_x = REDIS[0] - 150 - (i % 4) * 22
            q2 = clamp_local((pb - 0.05) / 0.3)
            x = APP[0] + 115 + (wait_x - APP[0] - 115) * q2
            if pb > 0.75:
                x = wait_x + (REDIS[0] - 115 - wait_x) * clamp_local((pb - 0.75) / 0.2)
            c.dot(x, top + 30 + (i // 4) * 22 - 22, r=6, color=GREEN if pb > 0.75 else MUTED)
        c.text(DB[0], DB[1] + 95, "数据库查询 1 次", 26, GREEN, alpha=ease(seg(pb, 0.6, 0.75)))
    c.text(640, 590, "示例代码实测：不加锁 100 次 → 加互斥锁 1 次", 28, AMBER, alpha=ease(seg(p, 0.9, 1)))


# ---------- 8. 雪崩 ----------
def _timeline(c: Canvas, x0: float, x1: float, a: float) -> None:
    c.line(x0, 470, x1, 470, MUTED, 2, a, arrow=True)
    c.text(x1, 495, "时间", 20, MUTED, alpha=a)
    c.text(x0 - 10, 300, "数据库压力", 18, MUTED, anchor="lm", alpha=a)


def b_avalanche(c: Canvas, p: float) -> None:
    c.title("问题三：缓存雪崩", 1.0)
    c.text(640, 140, "大量缓存在同一时刻过期，或者 Redis 整个挂了", 26, MUTED)
    # 左：所有 key 同一时刻过期 → 数据库压力一个尖峰
    c.text(340, 200, "过期时间都是 10 分钟", 26, RED, alpha=ease(seg(p, 0.03, 0.12)))
    _timeline(c, 110, 580, ease(seg(p, 0.05, 0.15)))
    for i in range(10):
        c.dot(360, 455 - i * 0.1, 8, RED, ease(seg(p, 0.1 + i * 0.01, 0.2 + i * 0.01)))
    h = 150 * ease(seg(p, 0.22, 0.32))
    if h > 1:
        c.rect(336, 440 - h, 384, 440, color=RED, radius=4)
    c.text(340, 540, "同一时刻全部失效 → 数据库被压垮", 22, RED, alpha=ease(seg(p, 0.3, 0.38)))
    # 右：加随机数，过期时间错开 → 数据库压力平稳
    c.text(940, 200, "10 分钟 + 随机 0~2 分钟", 26, GREEN, alpha=ease(seg(p, 0.42, 0.5)))
    _timeline(c, 710, 1180, ease(seg(p, 0.42, 0.5)))
    for i in range(10):
        x = 745 + i * 40
        c.dot(x, 455, 8, GREEN, ease(seg(p, 0.48 + i * 0.015, 0.55 + i * 0.015)))
        hh = 22 * ease(seg(p, 0.62 + i * 0.012, 0.7 + i * 0.012))
        if hh > 1:
            c.rect(x - 12, 440 - hh, x + 12, 440, color=GREEN, radius=4)
    c.text(940, 540, "错开失效 → 数据库压力平稳", 22, GREEN, alpha=ease(seg(p, 0.75, 0.82)))
    c.text(640, 600, "再加上：主从 + 哨兵、多级缓存、限流降级", 26, AMBER, alpha=ease(seg(p, 0.85, 0.95)))


# ---------- 9. 更多用法 ----------
USES = [("计数器 + 排行榜", "INCR · Sorted Set", BLUE), ("秒杀扣库存", "Lua 脚本 · 防超卖", RED),
        ("分布式锁", "SET NX PX · 唯一值", PURPLE), ("限流", "INCR + EXPIRE", TEAL)]


def b_uses(c: Canvas, p: float) -> None:
    c.title("不只是缓存", 1.0)
    for i, (n, s, col) in enumerate(USES):
        x = 350 + (i % 2) * 580
        y = 230 + (i // 2) * 180
        c.box(x, y, 500, 130, n, col, ease(seg(p, i * 0.2, 0.12 + i * 0.2)), size=34, sub=s)


# ---------- 10. 怎么选 ----------
def b_choose(c: Canvas, p: float) -> None:
    c.title("和同类怎么选？", 1.0)
    rows = [("一台服务器、数据小", "本地缓存", "Caffeine / lru_cache", GREEN),
            ("多台服务器要共享", "Redis", "缓存 · 锁 · 计数 · 排行", RED),
            ("消息不能丢、量大", "Kafka / RabbitMQ", "4.2、4.3 节", PURPLE)]
    for i, (cond, tool, note, col) in enumerate(rows):
        y = 210 + i * 120
        a = ease(seg(p, i * 0.22, 0.12 + i * 0.22))
        c.text(400, y, cond, 28, FG, anchor="rm", alpha=a)
        c.line(420, y, 560, y, MUTED, 3, seg(p, 0.05 + i * 0.22, 0.15 + i * 0.22))
        c.box(780, y, 380, 84, tool, col, a, size=30, sub=note)
    c.text(640, 590, "代码在仓库里：docker compose up --build 一条命令跑起来", 26, AMBER,
           alpha=ease(seg(p, 0.8, 0.95)))


BEATS = [
    Beat("这一节讲Redis。先记住一个比方：数据库是地下仓库，什么都有，但每次都要下楼翻找；Redis是灶台边的备菜台，放着最常用的东西，伸手就拿。",
         b_intro, new_page=True),
    Beat("Redis把数据放在内存里，一次查询通常不到一毫秒，比查数据库快十倍左右。代价是内存贵、放不下所有数据，断电时还可能丢数据。",
         b_fast, new_page=True),
    Beat("什么时候该引入它？数据库读压力大、热点数据被反复读取，多台服务器要共享登录状态，需要高频计数和排行榜，或者要跨服务器加锁和限流。"
         "反过来，流量很小、数据必须强一致、本地缓存就够用，或者慢的原因其实是没加索引，那就先别急着上Redis。", b_when, new_page=True),
    Beat("最常用的配合方式叫旁路缓存。读的时候先查Redis，没命中就去数据库，再把结果写回Redis，并设置过期时间。第二次再读，就直接命中缓存了。",
         b_read, new_page=True),
    Beat("写的时候，先改数据库，再删缓存。如果反过来先删缓存，另一个请求可能趁着数据库还没改完，把旧数据读回缓存，缓存就会一直是错的。",
         b_write, new_page=True),
    Beat("缓存有三个经典问题。第一个叫穿透：有人一直查不存在的数据，缓存永远不命中，每次都打到数据库。办法是把查不到也缓存一会儿，或者用布隆过滤器提前拦住。",
         b_penetration, new_page=True),
    Beat("第二个叫击穿：一个热门数据刚好过期，成百上千个请求同时冲向数据库。加一把互斥锁，只让一个请求去查，其他请求稍等片刻再读缓存。"
         "我们的示例代码实测，数据库查询从一百次降到了一次。", b_breakdown, new_page=True),
    Beat("第三个叫雪崩：大量缓存在同一时刻过期，或者Redis整个挂掉。办法是给过期时间加上随机数，让它们错开，再配上主从哨兵、多级缓存和限流降级。",
         b_avalanche, new_page=True),
    Beat("除了缓存，Redis还常用来做计数器和排行榜，用Lua脚本做秒杀扣库存防止超卖，用SET NX加过期时间做分布式锁，以及做简单的限流。",
         b_uses, new_page=True),
    Beat("最后是怎么选。只有一台服务器、数据又小，用本地缓存就好；多台服务器要共享数据，用Redis；消息不能丢、量又大，交给Kafka这样的消息队列。"
         "代码都在仓库里，一条命令就能跑起来，自己动手试一试。", b_choose, new_page=True, hold=1.5),
]

if __name__ == "__main__":
    render(BEATS, sys.argv[1] if len(sys.argv) > 1 else "../ch04-01-redis.mp4", watermark="ProjectArchitectureTutorial")
