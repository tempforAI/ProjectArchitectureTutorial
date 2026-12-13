"""
第 3 章第 4 节视频：什么时候用模式，什么时候 if-else 就够了（约 4.5 分钟）

预览：python ch03_04_when_to_use_patterns.py --preview /tmp/ch3_p.png
生成：python ch03_04_when_to_use_patterns.py ../ch03-04-when-to-use-patterns.mp4
"""
from explainer import (AMBER, BLUE, GREEN, MUTED, ORANGE, PINK, PURPLE, RED, TEAL, Arrow, Bubble, Card, Code,
                       Counter, Emoji, Flow, Mark, Panel, Pulse, Text, Video)


def Node(x, y, label, icon="", color=BLUE, w=170, h=140, sub="", size=24):
    """架构图节点：图标在上、名字在下。图标缩小一点，避免压住文字。"""
    return Card(x, y, w, h, label, sub, icon, color, layout="col", size=size, icon_size=h * 0.32)


v = Video("第 3 章 · 模块级设计", "3.4 什么时候用模式", accent=AMBER, accent2=TEAL)

v.cover("模式还是 if-else？", "看一段运费代码的一生",
        "第三章第四节。学了模式，什么时候该用，什么时候老老实实写 if-else？我们看一段运费代码的一生。",
        ["🤔", "📦", "🔀", "🧪"])

# ---------------------------------------------------------------- 1. 比喻
s = v.scene("小面馆不需要点菜系统", "疼了再用，用在疼的地方")
s.say("街角的小面馆只卖两种面，老板在小黑板上写两行字就够了。你给他上一套点菜系统，他只会嫌你添乱。")
s.add(Emoji(260, 270, "🍜", 110, float_amp=3), at="小面馆")
s.add(Card(260, 430, 320, 110, "小黑板", "牛肉面 · 炸酱面", "🖍️", GREEN, size=26), at="小黑板")
s.add(Mark(420, 300, True, 56), at="就够了")
s.say("三年后开成连锁店，三十道菜、套餐、会员价，这时候再靠老板的记性，一定出错。该上系统了。")
s.add(Emoji(900, 270, "🏬", 110, float_amp=3), at="连锁店")
s.add(Card(900, 430, 380, 110, "点菜系统", "30 道菜 · 套餐 · 会员价", "🖥️", BLUE, size=26), at="三十道菜")
s.add(Arrow((470, 430), (700, 430), color=AMBER, label="三年后"), at="三年后")
s.add(Text(640, 580, "模式不是越早越好：疼了再用，用在疼的地方", 28, AMBER, bold=True), at="该上系统了")

# ---------------------------------------------------------------- 2. v1
s = v.scene("v1：两种配送方式", "if-else 就是最好的写法")
s.say("业务刚起步，只有普通快递和同城配送两种。一个 if-else，二十行，所有规则在一屏之内。")
code = s.add(Code(50, 130, 720, 470, """long fee(ShippingOrder o) {
    if (o.kind().equals("STANDARD")) {
        // 普通快递：满 99 包邮，否则首重 8 元，续重 2 元
        if (o.subtotalCents() >= 9900) return 0;
        int kg = Math.max(1, (o.weightGram() + 999) / 1000);
        return 800 + (kg - 1) * 200L;
    } else if (o.kind().equals("SAME_CITY")) {
        // 同城：只送上海，满 199 包邮，否则 12 元
        if (!o.city().equals("上海"))
            throw new IllegalArgumentException("同城配送只支持上海");
        return o.subtotalCents() >= 19900 ? 0 : 1200;
    }
    throw new IllegalArgumentException("不支持：" + o.kind());
}""", "java", "ShippingFeeV1.java", size=17, type_speed=90), at="一个 if-else")
s.focus(code, [2, 3, 4, 5, 6], at="普通快递")
s.say("产品问同城满多少包邮，你看一眼就能回答。改门槛，改一个数字就完事。")
s.focus(code, [7, 8, 9, 10, 11], at="同城满多少")
s.add(Card(1040, 230, 360, 90, "一屏看完", "不用跳文件", "👀", GREEN, size=24), at="看一眼")
s.add(Card(1040, 360, 360, 90, "改一个数字", "测试跑一下就完事", "✏️", GREEN, size=24), at="改一个数字")

# ---------------------------------------------------------------- 3. 硬上策略
s = v.scene("如果现在就硬上策略模式", "为想象中的变化付费")
s.say("要是现在就硬上策略，二十行会变成五个文件、六十多行。读代码的人得来回跳，才能拼出运费怎么算。")
files = ["ShippingRule", "StandardRule", "SameCityRule", "Calculator", "ShippingConfig"]
for i, f in enumerate(files):
    s.add(Card(180 + i * 230, 230, 210, 80, f, "", "📄", RED, size=19), at=0.15 + i * 0.1)
s.add(Counter(330, 400, 20, 63, "{:.0f} 行", size=56, color=RED, duration=1.5), at="六十多行")
s.add(Text(330, 460, "代码量", 22, MUTED), at="六十多行")
s.add(Counter(900, 400, 1, 5, "{:.0f} 个文件", size=56, color=RED, duration=1.5), at="五个文件")
s.add(Text(900, 460, "来回跳", 22, MUTED), at="来回跳")
s.say("将来会不会加配送方式，谁也不知道。记住三次法则：第一次直接写，第二次忍一忍，第三次再重构。")
for i, (n, c) in enumerate([("第 1 次：直接写", GREEN), ("第 2 次：忍一忍", AMBER), ("第 3 次：重构", ORANGE)]):
    s.add(Card(260 + i * 380, 580, 330, 70, n, "", ["✍️", "😐", "🔧"][i], c, size=22),
          at=["第一次", "第二次", "第三次"][i])

# ---------------------------------------------------------------- 4. v2 长歪
s = v.scene("v2：一年后，长到了八种", "每个需求都在 if-else 里加一支")
s.say("一年过去，经济快递、次日达、冷链、大件、海外直邮、到店自提一个接一个，还加了会员规则和偏远地区规则。")
kinds = [("普通", BLUE), ("同城", BLUE), ("经济", AMBER), ("次日达", AMBER), ("冷链", AMBER), ("大件", AMBER),
         ("海外", AMBER), ("自提", AMBER)]
ats = ["一年过去", "一年过去", "经济快递", "次日达", "冷链", "大件", "海外直邮", "到店自提"]
for i, (n, c) in enumerate(kinds):
    s.add(Card(120 + (i % 4) * 190, 200 + (i // 4) * 100, 170, 70, n, "", "", c, size=22), at=ats[i])
s.add(Card(310, 420, 360, 70, "+ 会员规则  + 偏远地区", "", "➕", PINK, size=22), at="会员规则")
s.say("每次最省事的做法都是再加一个分支。于是这个方法从二十行，长到了九十多行。")
meth = s.add(Card(1000, 330, 340, 200, "fee()", "一个方法，8 个分支", "🐘", RED, layout="col", size=30, icon_size=60),
             at="再加一个分支")
s.add(Counter(1000, 500, 20, 93, "{:.0f} 行", size=48, color=RED, duration=2.0), at="二十行")
s.add(Pulse(meth, RED, duration=3), at="九十多行")

# ---------------------------------------------------------------- 5. 疼在哪
s = v.scene("说清楚疼在哪，才知道该不该动", "具体的信号")
s.say("你得说出具体的疼。一年里被改了七次。按公斤取整写了四遍，还有两种写法。冷链用大于号，其他都用大于等于，没人记得为什么。")
s.bullets(90, 190, [("📅", "一年被改 7 次，每次全量回归"), ("📋", "按 kg 取整写了 4 遍，2 种写法"),
                    ("❓", "冷链用 >，其他用 >="), ("👥", "物流组、会员组抢着改"), ("🧪", "想单测冷链，得先绕过 4 个分支")],
          ats=["七次", "四遍", "大于号", 0.95, 0.98], size=24, gap=72, max_w=560)
s.say("物流组和会员组抢着改它，想单独测冷链也很难。分支多不要紧，分支多、逻辑多、改得勤，还到处重复，才该动手。")
s.add(Panel(990, 360, 440, 330, "该重构的组合", RED), at="分支多不要紧")
for i, t in enumerate(["分支多", "每支逻辑多", "改得勤", "到处重复"]):
    s.add(Card(990, 250 + i * 75, 340, 58, t, "", "✔️", RED, size=22), at=["分支多、", "逻辑多", "改得勤", "到处重复"][i])

# ---------------------------------------------------------------- 6. 特征测试
s = v.scene("动手之前：特征测试", "问「现在是多少」，不问「应该是多少」")
s.say("重构是不改行为、只改结构。怎么证明行为没变？先补特征测试：用现在的代码跑一批样例，把结果原样记下来。")
inp = s.add(Node(180, 300, "27 个样例", "📥", BLUE, w=220, h=130, sub="每个分支和边界"), at="一批样例")
v2n = s.add(Node(520, 300, "v2 现在的代码", "🐘", AMBER, w=240, h=130), at="现在的代码")
rec = s.add(Node(880, 300, "原样记下", "📝", GREEN, w=220, h=130, sub="包括报错"), at="原样记下来")
a1 = s.add(Arrow(inp, v2n, color=BLUE), at="现在的代码")
s.add(Flow(a1, color=BLUE, icon="📦", count=2, speed=0.6), at="跑一批样例")
s.add(Arrow(v2n, rec, color=GREEN), at="原样记下来")
s.say("样例要覆盖每个分支、每个边界的两边，比如刚好九十九元和差一分。冷链刚好二百九十九元仍收运费，看着像漏洞，也照样锁住，重构完再单独找产品确认。")
s.add(Card(330, 520, 420, 80, "刚好 99 元 ／ 差 1 分", "边界两边各一个", "📏", BLUE, size=22), at="差一分")
s.add(Card(880, 520, 440, 80, "冷链 299 元仍收费", "可疑也先锁住，单独修", "🔒", AMBER, size=22), at="照样锁住")

# ---------------------------------------------------------------- 7. 重构步骤
s = v.scene("小步重构：每一步都跑测试", "红了就撤回上一步")
s.say("然后一小步一小步走。第一步，提取重复的小函数。第二步，每个分支提成一个方法。")
steps = [("① 提取重复函数", "kg()、rejectRemote()"), ("② 每支提成方法", "switch 里只剩一行"),
         ("③ 引入接口", "一种方式一个类"), ("④ 查表替换 switch", "Map<名字, 规则>")]
cards = {}


def step_card(i):
    t, sub = steps[i]
    return Card(180 + i * 305, 280, 270, 110, t, sub, "", TEAL, layout="col", size=23, sub_size=18)


for i in range(2):
    cards[i] = s.add(step_card(i), at=["第一步", "第二步"][i])
    s.add(Mark(180 + i * 305, 380, True, 40), at=["提取重复", "提成一个方法"][i])
s.say("第三步，引入接口，一种配送方式一个类。第四步，用查表替换 switch。每一步之后，同一套测试必须全绿，红了就撤回上一步。")
for i in range(2, 4):
    cards[i] = s.add(step_card(i), at=["第三步", "第四步"][i - 2])
    s.add(Mark(180 + i * 305, 380, True, 40), at=["引入接口", "查表替换"][i - 2])
s.add(Text(640, 470, "27 / 27 一致，全绿", 34, GREEN, bold=True), at="全绿")
s.say("其实做完第二步就已经好很多了，不疼的话完全可以停在那里。可疑的行为，最后单独提交修复。")
s.add(Pulse(cards[1], GREEN, duration=3), at="第二步")
s.add(Bubble(640, 580, "重构和修 bug，分两次提交", w=440, color=AMBER, icon="✂️", tail=None), at="单独提交")

# ---------------------------------------------------------------- 8. v3
s = v.scene("v3：策略 + 注册表", "加新方式 = 加一个类")
s.say("重构完，计算器只负责按名字查规则，八种配送方式各是一个小类，每个二十行左右。想单独测冷链，直接新建一个冷链规则就能测。")
calc = s.add(Node(640, 210, "ShippingFeeCalculator", "🧮", TEAL, w=380, h=110, sub="按名字查规则"), at="计算器")
names = ["普通", "同城", "经济", "次日达", "冷链", "大件", "海外", "自提"]
rules = []
for i, n in enumerate(names):
    nd = s.add(Card(130 + i * 146, 420, 132, 62, n, "", "", BLUE, size=20), at=0.45 + i * 0.06)
    rules.append(nd)
    s.add(Arrow(calc, nd, color=MUTED, dashed=True), at=0.45 + i * 0.06)
s.say("新需求夜间配送来了，只加一个类，已有的代码一行不动。在 Spring 里，加个组件注解就会被自动注入。")
night = s.add(Card(1080, 210, 300, 74, "夜间配送 NightRule", "新增，不改老代码", "🌙", GREEN, size=21), at="夜间配送")
s.add(Arrow(calc, night, color=GREEN), at="只加一个类")
s.add(Card(1080, 560, 300, 74, "@Component", "Spring 自动注入", "🌱", TEAL, size=21), at="组件注解")
s.add(Card(200, 560, 300, 74, "代价", "1 个文件变 11 个", "⚖️", AMBER, size=21), at="一行不动")

# ---------------------------------------------------------------- 9. 光谱
s = v.scene("不一定一步跳到策略", "中间还有好几档")
s.say("从 if-else 到策略之间还有好几档。分支多但算法一样、只是参数不同，用一张配置表就够了。")
spec = [("if-else", "2~3 支", GREEN), ("分支调方法", "一个类里", TEAL), ("配置表", "只是参数不同", BLUE),
        ("枚举带行为", "类型固定", PURPLE), ("策略", "常新增、逻辑多", ORANGE), ("规则引擎", "业务自己改", RED)]
for i, (n, sub, c) in enumerate(spec):
    s.add(Card(140 + i * 200, 300, 180, 110, n, sub, "", c, layout="col", size=23, sub_size=17),
          at=["if-else", "好几档", "配置表", "好几档", "策略", "好几档"][i])
s.add(Arrow((60, 400), (1220, 400), color=MUTED, label="越往右越灵活，也越重"), at="好几档")
s.add(Bubble(540, 520, "参数不同 ≠ 算法不同", w=340, color=BLUE, icon="💡", tail=None), at="只是参数不同")
s.say("类型固定的，可以用枚举。业务要自己在后台改规则，才考虑规则引擎，但测试和回滚都得另外建设。")
s.add(Pulse((740, 300, 90, 55), PURPLE, duration=2.5), at="枚举")
s.add(Bubble(1060, 520, "测试、回滚另外建设", w=300, color=RED, icon="⚠️", tail=None), at="规则引擎")

# ---------------------------------------------------------------- 10. 总结
s = v.scene("一句话总结", "疼了再用，先补测试，小步走")
s.say("两三个分支、很少变，if-else 最好，提前设计的扩展点，大多数会猜错方向。改得勤、分支长、到处重复，才是重构的信号。")
s.add(Card(330, 250, 480, 100, "2~3 支，很少变", "if-else 最好", "✅", GREEN, size=26), at="if-else 最好")
s.add(Card(950, 250, 480, 100, "改得勤 · 分支长 · 重复", "该重构了", "🔧", ORANGE, size=26), at="重构的信号")
s.say("动手之前先补特征测试，一小步跑一次。重构和修漏洞分开提交。下一节，我们讲 DDD 的战术设计。")
s.add(Card(330, 420, 480, 100, "先补特征测试", "锁住现在的行为", "🧪", TEAL, size=26), at="特征测试")
s.add(Card(950, 420, 480, 100, "小步走，分开提交", "红了就撤回", "👣", BLUE, size=26), at="分开提交")
s.add(Text(640, 580, "下一节：DDD 战术设计", 28, AMBER, bold=True), at="下一节")

if __name__ == "__main__":
    v.main("../ch03-04-when-to-use-patterns.mp4")
