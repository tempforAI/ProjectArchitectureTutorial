"""
第 1 章视频：架构选型方法论（约 2 分钟）

运行：python ch01_methodology.py ../ch01-methodology.mp4
"""
from __future__ import annotations

import sys

from engine import (AMBER, BLUE, FG, GREEN, MUTED, PANEL, PURPLE, RED, TEAL, Beat, Canvas, along, ease,
                    render, seg)


# ---------- 1. 片头 ----------
def b_intro(c: Canvas, p: float) -> None:
    a = ease(seg(p, 0, 0.3))
    c.text(640, 280, "第 1 章", 34, MUTED, alpha=a)
    c.text(640, 345, "架构选型方法论", 64, FG, alpha=ease(seg(p, 0.1, 0.4)))
    c.text(640, 420, "面对一堆方案，怎么做出靠谱的选择", 28, BLUE, alpha=ease(seg(p, 0.3, 0.6)))


# ---------- 2. 架构 = 改起来很贵的决定 ----------
def b_what(c: Canvas, p: float) -> None:
    c.title("架构是什么？", ease(seg(p, 0, 0.1)))
    c.text(340, 160, "改起来便宜", 30, GREEN, alpha=ease(seg(p, 0.05, 0.2)))
    c.box(340, 250, 420, 80, "今天的菜单、放多少盐", GREEN, ease(seg(p, 0.1, 0.25)), size=24)
    c.box(340, 350, 420, 80, "一个 if-else、按钮颜色", GREEN, ease(seg(p, 0.2, 0.35)), size=24)
    c.text(940, 160, "改起来很贵", 30, RED, alpha=ease(seg(p, 0.4, 0.55)))
    c.box(940, 250, 420, 80, "厨房在几楼、用什么灶", RED, ease(seg(p, 0.45, 0.6)), size=24)
    c.box(940, 350, 420, 80, "系统怎么拆、用什么数据库", RED, ease(seg(p, 0.55, 0.7)), size=24)
    a = ease(seg(p, 0.75, 0.95))
    c.box(640, 500, 700, 90, "架构 = 那些改起来很贵的决定", AMBER, a, size=32, fill_alpha=0.25)


# ---------- 3. 没有最好的架构 ----------
def b_nobest(c: Canvas, p: float) -> None:
    c.title("没有最好的架构", 1.0)
    c.text(330, 150, "3 人团队 + 8 个微服务", 26, FG, alpha=ease(seg(p, 0, 0.1)))
    names = ["用户", "商家", "订单", "支付", "通知", "评价", "搜索", "网关"]
    # 服务之间乱七八糟的调用（先画线，再画框盖在上面）
    pa = seg(p, 0.3, 0.45)
    for (i, j) in [(0, 5), (1, 6), (2, 3), (4, 7), (0, 2), (3, 6), (5, 1)]:
        x1, y1 = 170 + (i % 4) * 107, 230 + (i // 4) * 95
        x2, y2 = 170 + (j % 4) * 107, 230 + (j // 4) * 95
        c.line(x1, y1, x2, y2, RED, 2, pa, arrow=False, dash=True)
    for i, n in enumerate(names):
        x = 170 + (i % 4) * 107
        y = 230 + (i // 4) * 95
        c.box(x, y, 92, 64, n, PURPLE, ease(seg(p, 0.03 + i * 0.03, 0.12 + i * 0.03)), size=22)
    c.text(330, 420, "一半时间在处理「服务超时」", 24, RED, alpha=ease(seg(p, 0.4, 0.5)))
    c.check(330, 470, False, ease(seg(p, 0.42, 0.52)), 40)

    c.text(950, 150, "同样的需求：单体 + 数据库", 26, FG, alpha=ease(seg(p, 0.5, 0.6)))
    c.box(950, 250, 280, 90, "一个应用", BLUE, ease(seg(p, 0.55, 0.65)), sub="所有功能在一起")
    c.box(950, 380, 200, 70, "MySQL", TEAL, ease(seg(p, 0.6, 0.7)))
    c.line(950, 297, 950, 343, MUTED, 3, seg(p, 0.65, 0.72))
    c.text(950, 450, "两周上线", 26, GREEN, alpha=ease(seg(p, 0.7, 0.8)))
    c.check(950, 495, True, ease(seg(p, 0.72, 0.82)), 40)
    c.box(640, 590, 820, 64, "只有在当下的约束里，代价最能接受的架构", AMBER, ease(seg(p, 0.85, 1)), size=26)


# ---------- 4. 质量属性 ----------
ATTRS = [("性能", "出菜快不快", BLUE), ("可用性", "会不会关门", GREEN), ("可扩展性", "生意变好接得住吗", PURPLE),
         ("可维护性", "好不好改", TEAL), ("安全", "会不会被偷", RED), ("成本", "每月花多少钱", AMBER)]


def b_attrs(c: Canvas, p: float) -> None:
    c.title("先问：系统最在乎什么？", 1.0)
    for i, (name, sub, col) in enumerate(ATTRS):
        x = 250 + (i % 3) * 390
        y = 210 + (i // 3) * 140
        c.box(x, y, 330, 105, name, col, ease(seg(p, i * 0.06, 0.1 + i * 0.06)), size=30, sub=sub)
    # 互相打架
    a = ease(seg(p, 0.5, 0.62))
    c.rect(150, 470, 1130, 560, color=PANEL) if a > 0 else None
    c.text(640, 495, "加缓存 → 更快，但数据可能短暂不一致", 24, FG, alpha=a)
    c.text(640, 535, "拆服务 → 更好扩展，但开发和排查都更难", 24, FG, alpha=ease(seg(p, 0.58, 0.7)))
    c.text(640, 605, "只挑 2~3 个「必须做好」，其余「够用就行」", 28, AMBER, alpha=ease(seg(p, 0.78, 0.92)))


# ---------- 5. 三个现实 ----------
def b_reality(c: Canvas, p: float) -> None:
    c.title("影响选择的三个现实", 1.0)
    items = [("业务阶段", "探索 → 成长 → 成熟", BLUE), ("团队规模", "3 人 还是 100 人", PURPLE),
             ("流量预算", "先估算，再选型", AMBER)]
    for i, (n, s, col) in enumerate(items):
        c.box(250 + i * 390, 190, 330, 100, n, col, ease(seg(p, i * 0.08, 0.1 + i * 0.08)), size=30, sub=s)
    # 阶段 → 架构
    a = ease(seg(p, 0.25, 0.4))
    for i, (st, arch) in enumerate([("探索期", "单体"), ("成长期", "模块化单体"), ("成熟期", "按业务拆微服务")]):
        x = 250 + i * 390
        c.text(x, 300, f"{st}：{arch}", 22, MUTED, alpha=a)
    # 流量估算
    b = seg(p, 0.45, 0.85)
    c.rect(170, 360, 1110, 540, color=PANEL) if b > 0 else None
    c.text(640, 395, "例：日活 2 万的社区团购小程序", 26, FG, alpha=ease(seg(b, 0, 0.2)))
    c.text(640, 445, "2 万人 × 每人 50 次 ÷ 一天 86400 秒 × 高峰 5 倍", 26, MUTED, alpha=ease(seg(b, 0.2, 0.45)))
    c.text(640, 500, "≈ 58 次 / 秒", 40, GREEN, alpha=ease(seg(b, 0.5, 0.7)))
    c.text(640, 600, "一台普通服务器就够了 —— 先算量级，很多争论会自动消失", 26, AMBER,
           alpha=ease(seg(p, 0.85, 1)))


# ---------- 6. 两层决策 ----------
def b_layers(c: Canvas, p: float) -> None:
    c.title("两层决策：宏观 vs 模块", 1.0)
    a1 = ease(seg(p, 0, 0.2))
    c.box(640, 210, 900, 140, "", BLUE, a1)
    c.text(640, 175, "宏观架构：系统怎么拆、怎么部署、用什么中间件", 26, FG, alpha=a1)
    c.text(640, 225, "主要看「人」和「量」", 30, BLUE, alpha=ease(seg(p, 0.1, 0.3)))
    c.text(640, 258, "有几个团队？哪部分流量特别大？哪部分坏了不能拖垮别人？", 20, MUTED, alpha=ease(seg(p, 0.15, 0.35)))
    c.line(640, 285, 640, 345, MUTED, 3, seg(p, 0.35, 0.45))
    a2 = ease(seg(p, 0.4, 0.6))
    c.box(640, 420, 900, 140, "", GREEN, a2)
    c.text(640, 385, "模块设计：一个模块内部的代码怎么组织", 26, FG, alpha=a2)
    c.text(640, 435, "主要看「复杂度」和「变化」", 30, GREEN, alpha=ease(seg(p, 0.5, 0.7)))
    c.text(640, 468, "业务规则多复杂？哪里经常改？（经常变的地方才用设计模式）", 20, MUTED, alpha=ease(seg(p, 0.55, 0.75)))
    c.box(640, 590, 900, 70, "默认起点：宏观用模块化单体，模块内部先划清边界", AMBER, ease(seg(p, 0.8, 0.95)), size=26)


# ---------- 7. 加权打分 ----------
SCORES = [("单体", 85, BLUE), ("模块化单体", 82, GREEN), ("微服务", 61, PURPLE)]


def b_matrix(c: Canvas, p: float) -> None:
    c.title("用加权决策矩阵比较方案", 1.0)
    c.text(640, 150, "总分 = Σ（属性权重 × 方案得分）", 28, MUTED, alpha=ease(seg(p, 0, 0.15)))
    for i, (name, score, col) in enumerate(SCORES):
        y = 250 + i * 95
        a = ease(seg(p, 0.15 + i * 0.12, 0.25 + i * 0.12))
        c.text(330, y, name, 30, FG, anchor="rm", alpha=a)
        c.bar(360, y, score * 7.5, 54, seg(p, 0.18 + i * 0.12, 0.4 + i * 0.12), col)
        if seg(p, 0.35 + i * 0.12, 0.45 + i * 0.12) > 0:
            c.text(360 + score * 7.5 + 50, y, f"{score}", 32, FG, alpha=ease(seg(p, 0.35 + i * 0.12, 0.45 + i * 0.12)))
    c.text(640, 560, "分数不是终点，是逼着大家把「为什么」说出来", 30, AMBER, alpha=ease(seg(p, 0.78, 0.95)))


# ---------- 8. ADR ----------
def b_adr(c: Canvas, p: float) -> None:
    c.title("把决定写下来：ADR", 1.0)
    a = ease(seg(p, 0, 0.12))
    c.rect(400, 130, 880, 610, color=PANEL, outline=None) if a > 0 else None
    c.text(640, 165, "ADR-001：后端采用模块化单体", 26, FG, alpha=a)
    rows = ["背景", "考虑过的方案", "决定", "理由", "代价与风险", "重新评估的信号"]
    for i, r in enumerate(rows):
        ai = ease(seg(p, 0.12 + i * 0.1, 0.22 + i * 0.1))
        y = 225 + i * 62
        col = AMBER if i == len(rows) - 1 else BLUE
        c.dot(450, y, 7, col, ai)
        c.text(475, y, r, 26, FG if i < len(rows) - 1 else AMBER, anchor="lm", alpha=ai)


# ---------- 9. 总结 ----------
def b_summary(c: Canvas, p: float) -> None:
    c.title("本章小结", 1.0)
    steps = [("1", "排优先级", BLUE), ("2", "估算量级", GREEN), ("3", "宏观看人和量", PURPLE),
             ("4", "模块看复杂度和变化", TEAL), ("5", "写下 ADR", AMBER)]
    for i, (n, s, col) in enumerate(steps):
        y = 180 + i * 82
        a = ease(seg(p, i * 0.12, 0.1 + i * 0.12))
        c.dot(380, y, 24, col, a)
        c.text(380, y, n, 24, (18, 24, 38), alpha=a)
        c.text(430, y, s, 32, FG, anchor="lm", alpha=a)
    c.text(640, 620, "下一章：单体、微服务、事件驱动逐个拆解", 26, MUTED, alpha=ease(seg(p, 0.75, 0.9)))


BEATS = [
    Beat("欢迎来到架构教程第一章。这一章不讲具体技术，只讲一件事：面对一堆架构方案，怎么做出靠谱的选择。", b_intro,
         new_page=True),
    Beat("先打个比方。开一家饭馆，今天卖什么菜、汤里放多少盐，随时都能改；可厨房开在几楼、用什么灶，装修好了再改，就要停业砸墙。"
         "软件也一样，架构，就是那些改起来很贵的决定。", b_what, new_page=True),
    Beat("一个三个人的创业团队，把小程序拆成了八个微服务，结果一半时间都在处理服务之间的超时。"
         "同样的需求，一个应用加一个数据库，两周就能上线。没有最好的架构，只有在当下的约束里，代价最能接受的架构。",
         b_nobest, new_page=True),
    Beat("做选择之前，先问系统最在乎什么：性能、可用性、可扩展性、可维护性、安全和成本，这六个叫质量属性。"
         "它们互相打架：加缓存更快，数据却可能短暂不一致；拆服务更好扩展，开发却更难。所以要排优先级，只挑两三个必须做好的。",
         b_attrs, new_page=True),
    Beat("然后看三个现实：业务在哪个阶段，团队有多少人，流量到底有多大。"
         "比如日活两万的社区团购小程序，算下来高峰每秒不到六十个请求，一台普通服务器就够了。先算清量级，很多争论会自动消失。",
         b_reality, new_page=True),
    Beat("架构决策分两层。宏观架构决定系统怎么拆，主要看人和量：有几个团队，流量差别大不大。"
         "模块设计决定一个模块内部怎么写，主要看业务规则多复杂，哪里经常变。默认的起点是：宏观上用模块化单体，模块内部先划清边界。",
         b_layers, new_page=True),
    Beat("比较方案时，用加权决策矩阵：给每个属性一个权重，给每个方案打分，乘起来再相加。"
         "社区团购的例子里，单体八十五分，模块化单体八十二分，微服务六十一分。分数不是终点，而是逼着大家把为什么说出来。",
         b_matrix, new_page=True),
    Beat("最后，把决定写成一份架构决策记录，简称ADR：背景、考虑过的方案、决定、理由、代价，以及出现什么信号时要重新评估。"
         "半年后有人问为什么这样设计，答案就在这里。", b_adr, new_page=True),
    Beat("总结一下：先排优先级，再估算量级，宏观看人和量，模块看复杂度和变化，最后写下决定。下一章，我们逐个拆解单体、微服务和事件驱动架构。",
         b_summary, new_page=True, hold=1.5),
]

if __name__ == "__main__":
    render(BEATS, sys.argv[1] if len(sys.argv) > 1 else "../ch01-methodology.mp4", watermark="ProjectArchitectureTutorial")
