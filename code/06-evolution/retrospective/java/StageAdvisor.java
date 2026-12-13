import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStreamReader;
import java.io.PrintStream;
import java.math.BigDecimal;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * 演进阶段顾问：把第 6 章「十年演进」收成一个可以照着用的小工具。
 *
 * 你输入系统现在的几个指标（日活、数据库 CPU、P99、研发人数、发布回滚次数、大促峰值……）
 * 和已经做过的改造（缓存、消息队列、微服务、限流熔断），它告诉你：
 *   1. 你现在在第几步（v1 到 v5）；
 *   2. 每一步的信号有没有出现：该做了、临近警戒线、还早，或者「可能做早了」；
 *   3. 下一步做什么，不做会怎样，做了要付出什么代价。
 *
 * 规则全部来自第 6 章每一节 ADR 里写的「重新评估的信号」，阈值是教程里的经验值，
 * 你可以按自己团队的情况改 STEPS 里的数字。
 *
 * 用法（JDK 17+，单文件直接运行，不需要 Maven）：
 *   java StageAdvisor.java                                   交互式，一项一项问，回车用默认值
 *   java StageAdvisor.java --metrics db_cpu=85,read_p99=1200 非交互，没给的项用默认值
 *   java StageAdvisor.java --demo                            故事里五个年份 + 一个反面例子走一遍
 *   java StageAdvisor.java --list                            列出所有指标的名字、含义和默认值
 *
 * 规则和 Python 版（python/stage_advisor.py）完全一致，输出逐字相同。
 */
public class StageAdvisor {

    static final PrintStream OUT = new PrintStream(System.out, true, StandardCharsets.UTF_8);
    static final PrintStream ERR = new PrintStream(System.err, true, StandardCharsets.UTF_8);

    // ---------------------------------------------------------------- 指标

    /** flag 为 true 表示是「做没做过」的 y/n 问题 */
    record Metric(String key, String question, String unit, double def, boolean flag) {
        Metric(String key, String question, String unit, double def) {
            this(key, question, unit, def, false);
        }
    }

    static final List<Metric> METRICS = List.of(
            new Metric("dau", "日活多少万人？", "万", 1),
            new Metric("read_qps", "晚高峰商品详情（读接口）每秒多少请求？", " QPS", 20),
            new Metric("db_cpu", "晚高峰数据库 CPU 百分之多少？", "%", 10),
            new Metric("read_p99", "商品详情 P99 多少毫秒？", " ms", 80),
            new Metric("write_p99", "下单 / 支付回调 P99 多少毫秒？", " ms", 300),
            new Metric("downstream_incidents", "最近一个月，短信、物流这类下游出故障拖垮主流程几次？", " 次", 0),
            new Metric("devs", "后端研发多少人？", " 人", 3),
            new Metric("rollbacks", "上个季度因为别人的改动，发布被回滚或推迟几次？", " 次", 0),
            new Metric("peak_ratio", "大促预估峰值是压测容量的几倍？（比如 1 万 ÷ 2500 = 4）", " 倍", 0.1),
            new Metric("cascade_incidents", "最近半年，一个服务变慢拖垮整站几次？", " 次", 0),
            new Metric("has_cache", "已经用 Redis 做缓存了吗？", "", 0, true),
            new Metric("has_mq", "已经用 Kafka 之类的消息队列做异步了吗？", "", 0, true),
            new Metric("has_services", "已经按业务拆成多个服务了吗？", "", 0, true),
            new Metric("has_resilience", "已经有限流、熔断、降级了吗？", "", 0, true));

    static final Map<String, Metric> BY_KEY = new LinkedHashMap<>();

    static {
        for (Metric m : METRICS) {
            BY_KEY.put(m.key(), m);
        }
    }

    /** 85.0 打印成 85，0.5 打印成 0.5：和 Python 版的 Decimal.normalize 一致 */
    static String fmt(double x) {
        return BigDecimal.valueOf(x).stripTrailingZeros().toPlainString();
    }

    // ---------------------------------------------------------------- 每一步的信号

    /** 打印信号时用的短名字 */
    static final Map<String, String> LABELS = Map.ofEntries(
            Map.entry("dau", "日活"),
            Map.entry("read_qps", "详情读请求"),
            Map.entry("db_cpu", "数据库 CPU"),
            Map.entry("read_p99", "详情 P99"),
            Map.entry("write_p99", "下单 P99"),
            Map.entry("downstream_incidents", "下游拖垮主流程"),
            Map.entry("devs", "研发人数"),
            Map.entry("rollbacks", "季度回滚"),
            Map.entry("peak_ratio", "大促峰值 / 容量"),
            Map.entry("cascade_incidents", "雪崩事故"),
            Map.entry("has_services", "已经拆成多个服务"));

    /** op：">="、">" 或 "<" */
    record Check(String key, String op, double limit) {
        boolean hit(Map<String, Double> m) {
            double v = m.get(key);
            return switch (op) {
                case ">=" -> v >= limit;
                case ">" -> v > limit;
                default -> v < limit;
            };
        }

        String describe(Map<String, Double> m) {
            String unit = BY_KEY.get(key).unit();
            if (BY_KEY.get(key).flag()) {
                return LABELS.get(key) + "：" + (m.get(key) >= 1 ? "是" : "否");
            }
            return LABELS.get(key) + " " + fmt(m.get(key)) + unit + "（线：" + op + " " + fmt(limit) + unit + "）";
        }
    }

    /** mode："any" 任一条命中就算；"all" 全部命中才算 */
    record Signal(String mode, List<Check> checks) {
        List<String> hits(Map<String, Double> m) {
            List<String> got = new ArrayList<>();
            for (Check c : checks) {
                if (c.hit(m)) {
                    got.add(c.describe(m));
                }
            }
            if (mode.equals("all") && got.size() < checks.size()) {
                return List.of();
            }
            return got;
        }
    }

    static Signal anyOf(Check... checks) {
        return new Signal("any", List.of(checks));
    }

    static Signal allOf(Check... checks) {
        return new Signal("all", List.of(checks));
    }

    /**
     * fire：命中就该做了；near：到了警戒线的 70% 左右，开始准备方案；
     * small：规模还很小，已经做了的话多半是做早了。
     */
    record Step(String version, String title, String shortName, String flag, Signal fire, Signal near,
                Signal small, String action, String cost, String tooEarly, String tooLate) {}

    static final List<Step> STEPS = List.of(
            new Step("v2", "6.2 加 Redis 缓存", "Redis 缓存", "has_cache",
                    anyOf(new Check("db_cpu", ">=", 70), new Check("read_p99", ">", 500)),
                    anyOf(new Check("db_cpu", ">=", 50), new Check("read_p99", ">=", 350)),
                    allOf(new Check("read_qps", "<", 200), new Check("db_cpu", "<", 50)),
                    "热点读走 Cache Aside（先读缓存，没有再查库并回填），过期时间加随机值防雪崩",
                    "多一个要运维的 Redis；缓存和数据库会短暂不一致，要想好更新策略",
                    "12 QPS 的系统带着 Redis 上线，开发变慢，提升没人感受得到",
                    "数据库 CPU 长期打满，大促当晚数据库被读请求打挂"),
            new Step("v3", "6.3 加 Kafka 做异步", "Kafka 异步", "has_mq",
                    anyOf(new Check("write_p99", ">", 1000), new Check("downstream_incidents", ">=", 1)),
                    // 第一年回调也要 800 毫秒，但每天几百单没人在意，所以「临近」还要看规模
                    allOf(new Check("write_p99", ">=", 700), new Check("dau", ">=", 10)),
                    allOf(new Check("dau", "<", 10), new Check("write_p99", "<", 700),
                            new Check("downstream_incidents", "<", 1)),
                    "主流程只做必须同步的事，发「订单已支付」事件，积分、短信、物流各自消费，消费端做幂等",
                    "从强一致变成最终一致；要处理重复消息、积压、死信",
                    "每天几百单却要伺候 Kafka 集群、写幂等、查 lag，3 个人里 1 个整天在管中间件",
                    "物流一抖，用户付了钱订单还是待支付，客服被打爆，还要人工补单"),
            new Step("v4", "6.4 拆成微服务", "微服务", "has_services",
                    // 两条都要有：人多但发布不打架，说明模块化单体还管得住
                    allOf(new Check("devs", ">=", 30), new Check("rollbacks", ">=", 3)),
                    anyOf(new Check("devs", ">=", 20), new Check("rollbacks", ">=", 3)),
                    allOf(new Check("devs", "<", 15)),
                    "按业务边界拆，数据库跟着拆；先拆改动最频繁的，用绞杀者模式一步步迁，跨服务写用 Saga",
                    "网络调用、分布式事务、数据迁移；至少 1 到 2 人专职基础设施",
                    "8 个人维护十几个服务，一个需求改五个仓库，分布式事务的坑一个不少",
                    "40 个人挤一个仓库，每周一个发布窗口，一个模块出错全站回滚"),
            new Step("v5", "6.5 限流、熔断、降级", "限流熔断降级", "has_resilience",
                    anyOf(new Check("peak_ratio", ">=", 0.8), new Check("cascade_incidents", ">=", 1)),
                    anyOf(new Check("peak_ratio", ">=", 0.5)),
                    allOf(new Check("has_services", "<", 1), new Check("peak_ratio", "<", 0.5),
                            new Check("cascade_incidents", "<", 1)),
                    "网关令牌桶限流，调用方加熔断器，非核心功能准备降级兜底，秒杀走 Redis 预扣 + 异步落库",
                    "一部分用户会收到 429；秒杀变成最终一致；参数每次大促前都要压测重调",
                    "超时、熔断、降级几乎没有太早；只有限流阈值和秒杀架构，没有真实流量时定不准",
                    "大促零点雪崩，整站 502，挂几十分钟"));

    static final List<String> STAGES = List.of("v1 一个单体（6.1）", "v2 单体 + Redis 缓存（6.2）",
            "v3 单体 + Redis + Kafka 异步（6.3）", "v4 微服务（6.4）", "v5 微服务 + 限流熔断降级（6.5）");

    // ---------------------------------------------------------------- 判断

    static void advise(Map<String, Double> m) {
        boolean[] done = new boolean[STEPS.size()];
        for (int i = 0; i < STEPS.size(); i++) {
            done[i] = m.get(STEPS.get(i).flag()) >= 1;
        }
        int stage = 0;
        while (stage < STEPS.size() && done[stage]) {
            stage++;
        }
        List<String> made = new ArrayList<>(List.of("单体"));
        boolean skipped = false;
        for (int i = 0; i < STEPS.size(); i++) {
            if (done[i]) {
                made.add(STEPS.get(i).shortName());
                if (i >= stage) {
                    skipped = true;
                }
            }
        }
        OUT.println("==== 你的系统现在在哪 ====");
        OUT.println("已经做了：" + String.join(" + ", made));
        OUT.println("当前阶段：" + STAGES.get(stage));
        if (skipped) {
            OUT.println("提醒：你跳过了中间某一步。没关系，顺序不是死的，每一步都只看自己的信号。");
        }
        OUT.println();

        OUT.println("==== 逐步检查 ====");
        List<Step> todo = new ArrayList<>();
        List<Step> watch = new ArrayList<>();
        List<Step> early = new ArrayList<>();
        for (int i = 0; i < STEPS.size(); i++) {
            Step step = STEPS.get(i);
            boolean d = done[i];
            List<String> fired = step.fire().hits(m);
            // 已经拆了服务却还没有熔断降级：不管流量多大都该补上，这一步「没有太早」
            if (step.version().equals("v5") && fired.isEmpty() && m.get("has_services") >= 1) {
                fired = List.of("已经拆成多个服务：每个远程调用都该有超时、熔断和降级");
            }
            List<String> near = fired.isEmpty() ? step.near().hits(m) : List.of();
            List<String> small = step.small().hits(m);
            OUT.println("[" + step.version() + "] " + step.title());
            if (d && (!fired.isEmpty() || !near.isEmpty())) {
                OUT.println("  状态：已做，信号还在，做得对");
                for (String h : fired.isEmpty() ? near : fired) {
                    OUT.println("  信号：" + h);
                }
            } else if (d && !small.isEmpty()) {
                OUT.println("  状态：已做，但规模还很小，可能做早了");
                for (String h : small) {
                    OUT.println("  规模：" + h);
                }
                OUT.println("  过早的代价：" + step.tooEarly());
                early.add(step);
            } else if (d) {
                // 做完以后症状消失是正常的：缓存上了，数据库 CPU 自然就降了
                OUT.println("  状态：已做，当初的症状已经消失，继续盯住它的重新评估信号");
            } else if (!fired.isEmpty()) {
                OUT.println("  状态：该做了");
                for (String h : fired) {
                    OUT.println("  信号：" + h);
                }
                OUT.println("  太晚的代价：" + step.tooLate());
                todo.add(step);
            } else if (!near.isEmpty()) {
                OUT.println("  状态：临近警戒线，开始准备方案（从决策到上线通常要几周）");
                for (String h : near) {
                    OUT.println("  信号：" + h);
                }
                watch.add(step);
            } else {
                OUT.println("  状态：还早，别急");
                OUT.println("  过早的代价：" + step.tooEarly());
            }
        }
        OUT.println();

        OUT.println("==== 下一步 ====");
        if (!todo.isEmpty()) {
            for (int i = 0; i < todo.size(); i++) {
                Step step = todo.get(i);
                OUT.println((i + 1) + ". " + step.title() + "：" + step.action());
                OUT.println("   要付出的代价：" + step.cost());
            }
            OUT.println("记得写一份 ADR：背景（上面的信号）、决定、代价、重新评估的信号。");
        } else if (!watch.isEmpty()) {
            OUT.println("现在不用动架构。盯住这几项，到线就动手：");
            for (Step step : watch) {
                OUT.println("- " + step.title() + "：" + step.action());
            }
        } else {
            OUT.println("现在的架构够用。把上面这些指标接进监控，设好告警线，比提前改架构更值。");
        }
        if (!early.isEmpty()) {
            List<String> names = new ArrayList<>();
            for (Step step : early) {
                names.add(step.shortName());
            }
            OUT.println("另外，" + String.join("、", names) + "可能做早了。先别急着推倒重来：算一算它们每月占掉多少人力，");
            OUT.println("新功能不要再往上加新组件；等规模上来，它们会变成「做得对」。");
        }
    }

    // ---------------------------------------------------------------- 输入

    static void fail(String msg) {
        ERR.println(msg);
        System.exit(1);
    }

    static Map<String, Double> defaults() {
        Map<String, Double> m = new LinkedHashMap<>();
        for (Metric x : METRICS) {
            m.put(x.key(), x.def());
        }
        return m;
    }

    static Map<String, Double> parseMetrics(String text) {
        Map<String, Double> m = defaults();
        for (String raw : text.split(",")) {
            String part = raw.strip();
            if (part.isEmpty()) {
                continue;
            }
            int eq = part.indexOf('=');
            if (eq < 0) {
                fail("格式应该是 名字=值，比如 db_cpu=85，收到：" + part);
            }
            String k = part.substring(0, eq).strip();
            String v = part.substring(eq + 1).strip();
            if (!BY_KEY.containsKey(k)) {
                fail("没有这个指标：" + k + "（用 --list 查看所有指标）");
            }
            try {
                m.put(k, parseValue(BY_KEY.get(k), v));
            } catch (NumberFormatException e) {
                fail("值看不懂：" + part);
            }
        }
        return m;
    }

    static double parseValue(Metric metric, String raw) {
        String s = raw.strip().toLowerCase();
        if (metric.flag()) {
            if (s.equals("y") || s.equals("yes") || s.equals("1")) {
                return 1;
            }
            if (s.equals("n") || s.equals("no") || s.equals("0")) {
                return 0;
            }
            throw new NumberFormatException(raw);
        }
        return Double.parseDouble(s);
    }

    static Map<String, Double> interactive() throws IOException {
        BufferedReader in = new BufferedReader(new InputStreamReader(System.in, StandardCharsets.UTF_8));
        OUT.println("回答下面几个问题，直接回车表示用方括号里的默认值。");
        Map<String, Double> m = new LinkedHashMap<>();
        for (Metric metric : METRICS) {
            String def = metric.flag() ? (metric.def() >= 1 ? "y" : "n") : fmt(metric.def());
            String hint = metric.flag() ? "（y/n）" : "";
            while (true) {
                OUT.print("  " + metric.question() + hint + "[" + def + "]：");
                OUT.flush();
                String line = in.readLine();
                String raw = line == null ? "" : line.strip();
                try {
                    m.put(metric.key(), raw.isEmpty() ? metric.def() : parseValue(metric, raw));
                    break;
                } catch (NumberFormatException e) {
                    OUT.println("  没看懂，请输入数字" + (metric.flag() ? "，或 y / n" : ""));
                }
            }
        }
        OUT.println();
        return m;
    }

    // ---------------------------------------------------------------- 预设：故事里的五个年份

    static final String[][] DEMOS = {
            {"第一年：刚上线，3 个后端",
                    "dau=0.5,read_qps=12,db_cpu=5,read_p99=80,write_p99=800,devs=3"},
            {"第二年：日活 30 万，详情页转圈",
                    "dau=30,read_qps=1500,db_cpu=85,read_p99=1200,write_p99=850,devs=6,peak_ratio=0.3"},
            {"第三年：物流一慢，支付回调跟着慢",
                    "dau=100,read_qps=3000,db_cpu=35,read_p99=60,write_p99=2500,downstream_incidents=2,devs=8,"
                            + "rollbacks=1,peak_ratio=0.4,has_cache=y"},
            {"第五年：40 人挤一个仓库",
                    "dau=300,read_qps=8000,db_cpu=40,read_p99=70,write_p99=300,devs=40,rollbacks=6,peak_ratio=0.5,"
                            + "has_cache=y,has_mq=y"},
            {"第七年：第一次大促",
                    "dau=800,read_qps=20000,db_cpu=45,read_p99=90,write_p99=350,devs=60,rollbacks=1,peak_ratio=4,"
                            + "cascade_incidents=1,has_cache=y,has_mq=y,has_services=y"},
            {"反面例子：4 个人照着大厂的架构起步",
                    "dau=1,read_qps=20,db_cpu=8,read_p99=90,write_p99=200,devs=4,has_cache=y,has_mq=y,has_services=y,"
                            + "has_resilience=y"},
    };

    static void listMetrics() {
        for (Metric x : METRICS) {
            String def = x.flag() ? (x.def() >= 1 ? "y" : "n") : fmt(x.def());
            OUT.println(x.key() + "=" + def + "  " + x.question());
        }
    }

    public static void main(String[] args) throws IOException {
        List<String> argv = Arrays.asList(args);
        if (argv.contains("--list")) {
            listMetrics();
            return;
        }
        if (argv.contains("--demo")) {
            String bar = "#".repeat(72);
            for (String[] demo : DEMOS) {
                OUT.println(bar);
                OUT.println("# " + demo[0]);
                OUT.println("# --metrics " + demo[1]);
                OUT.println(bar);
                advise(parseMetrics(demo[1]));
                OUT.println();
            }
            return;
        }
        int i = argv.indexOf("--metrics");
        if (i >= 0) {
            if (i + 1 >= argv.size()) {
                fail("--metrics 后面要跟 名字=值,名字=值");
            }
            advise(parseMetrics(argv.get(i + 1)));
            return;
        }
        advise(interactive());
    }
}
