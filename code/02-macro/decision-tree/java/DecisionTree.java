import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * 宏观架构决策树：把第 2 章的九种架构收成一棵可以照着走的树。
 *
 * 它分两部分问你问题：
 *   第一部分「部署形态」：系统打成几个包、跑成几个进程？结论是单体、模块化单体或微服务之一。
 *   第二部分「叠加的工具」：事件驱动、CQRS、事件溯源、Serverless、六边形，哪些值得局部用上？
 * 最后输出一个「推荐组合」，每一步都写明理由，并告诉你什么信号出现时该回来再走一遍。
 *
 * 用法（JDK 17+，单文件直接运行，不需要 Maven）：
 *   java DecisionTree.java                        交互式，一问一答，输入 y 或 n
 *   java DecisionTree.java --answers n,y,y,n,y,n  非交互，按提问顺序给出答案
 *   java DecisionTree.java --demo                 三个预设团队走一遍，最后对比
 *   java DecisionTree.java --print-tree           打印整棵树的 mermaid 源码
 *
 * 规则和 Python 版（python/decision_tree.py）完全一致，输出逐字相同。
 */
public class DecisionTree {

    record Question(String text, String yes, String no, String yesWhy, String noWhy) {}

    /** distributed：是否已经是多个服务，决定事件驱动该用什么工具 */
    record Leaf(String deploy, String detail, String revisit, boolean distributed) {}

    /** needs：只有前面某个叠加项答「是」时才问 */
    record Addon(String key, String text, String slot, String yesPick, String noPick, String why, String needs) {}

    // ---------------------------------------------------------------- 第一部分：部署形态

    static final String START = "teams";
    static final Map<String, Question> TREE = new LinkedHashMap<>();
    static final Map<String, Leaf> LEAVES = new LinkedHashMap<>();

    static {
        TREE.put("teams", new Question(
                "后端能分成 3 个以上、各自独立交付的小组吗？", "signals", "lifetime",
                "多个小组挤在一个部署单元里，才会出现发布排队、互相拖累",
                "一两个小组，一个部署单元完全管得过来"));
        TREE.put("lifetime", new Question(
                "项目要持续迭代一年以上，业务模块超过 3 个吗？", "L_modular", "L_monolith",
                "会长期长大，现在就把模块边界划清，将来拆不拆都主动",
                "小而短的项目，最简单的结构就是最好的结构"));
        TREE.put("signals", new Question(
                "2.10 节的「真信号」出现 3 个以上了吗？（发布互相拖累、流量差异大、故障互相拖累……）", "foundation", "L_modular",
                "痛是真的，而且能用数字说清楚",
                "人多但还不痛，拆分只会让你更慢"));
        TREE.put("foundation", new Question(
                "CI/CD、日志与链路追踪、容器化这些地基都齐了吗？", "legacy", "L_pilot",
                "能承受多个服务的发布、排查和部署成本",
                "地基没打好就拆，会得到难维护的分布式单体"));
        TREE.put("legacy", new Question(
                "要集成很多异构老系统（ERP、财务、银行接口），而且有集中治理要求吗？", "L_micro_integration", "L_micro",
                "老系统要统一接入、统一治理，需要一个集成层",
                "没有沉重的历史包袱，服务之间直接用 HTTP 或 gRPC 和事件"));

        LEAVES.put("L_monolith", new Leaf(
                "单体（2.1）",
                "一个包、一个库，最快上线。代码按 Controller / Service / Repository 分层（2.2）就够了。",
                "业务模块超过 3 个、开发超过 8 人，或者开始出现「这段代码该放哪」的争论", false));
        LEAVES.put("L_modular", new Leaf(
                "模块化单体（2.3）",
                "还是一个包、一个库，但按业务分模块，模块之间只走公开接口和事件，用 Spring Modulith 或 import-linter 守住边界。",
                "发布互相拖累、某个模块流量远超其他模块、一个模块出问题拖垮全站，这类信号出现 3 个以上", false));
        LEAVES.put("L_pilot", new Leaf(
                "模块化单体（2.3），先补地基，最多试点拆一个",
                "主体保持模块化单体；先补齐 CI/CD、链路追踪、容器化，同时挑最独立的一个模块（比如搜索）用绞杀者模式试点（2.10）。",
                "地基补齐、试点服务稳定运行一个月以上，就可以按 2.10 节的排名继续拆", false));
        LEAVES.put("L_micro", new Leaf(
                "微服务（2.6），用绞杀者模式渐进拆分（2.10）",
                "按业务能力拆服务，每个服务有自己的库；Spring Cloud Gateway 做入口，Nacos 做注册和配置，OpenFeign 或 gRPC 做调用。",
                "一个需求要同时改好几个服务、服务数超过开发人数，说明拆多了，考虑合并（2.10 反向演进）", true));
        LEAVES.put("L_micro_integration", new Leaf(
                "微服务（2.6）+ 集成层（借鉴 2.5 SOA）",
                "业务按微服务拆；老系统通过 API 网关或集成平台统一接入、做协议转换，但别把业务逻辑塞进总线，那是 ESB 的老问题。",
                "集成层变成所有需求都要改的瓶颈，就把转换逻辑下放回各个服务的防腐层", true));
    }

    // ---------------------------------------------------------------- 第二部分：叠加的工具

    static final List<Addon> ADDONS = List.of(
            new Addon("event", "下单后有多个后续动作（扣库存、加积分、发通知），而且可以晚几秒完成吗？", "通信方式",
                    "事件驱动（2.7）", "同步调用为主",
                    "后续动作各自订阅事件，下单接口不用等它们，也不用知道它们是谁", ""),
            new Addon("cqrs", "读和写的差别很大吗？（复杂报表、多维搜索，读的量远大于写）", "读写与数据",
                    "CQRS（2.8）：写模型和读模型分开", "一套模型读写都用",
                    "读模型按页面需要投影成宽表或搜索索引，写模型只管业务规则", ""),
            new Addon("es", "需要知道任意历史时刻的状态、完整审计，或者要能回放重建吗？", "读写与数据",
                    "再加事件溯源（2.8）：只存事件，状态靠回放", "",
                    "事件就是事实，审计和回放天然就有", "cqrs"),
            new Addon("serverless", "有定时报表、图片处理、Webhook 这类偶发、短时、无状态的任务吗？", "边角任务",
                    "Serverless 函数（2.9）", "跟着主系统一起部署",
                    "没请求不花钱，突发时平台自动扩，核心服务不受影响", ""),
            new Addon("hexagonal", "业务规则复杂、要长期维护，或者以后可能换数据库、换外部服务吗？", "代码组织",
                    "六边形 / 整洁架构（2.4）", "分层（2.2）",
                    "业务核心不依赖框架和数据库，换适配器就能换工具，迁移和测试都容易", ""));

    static final List<String> SLOTS = List.of("部署形态", "代码组织", "通信方式", "读写与数据", "边角任务");

    static final Map<String, String> CHAPTERS = new LinkedHashMap<>();

    static {
        String[][] c = {{"2.1", "01-monolith.md"}, {"2.2", "02-layered.md"}, {"2.3", "03-modular-monolith.md"},
                {"2.4", "04-hexagonal-clean.md"}, {"2.5", "05-soa-esb.md"}, {"2.6", "06-microservices.md"},
                {"2.7", "07-event-driven.md"}, {"2.8", "08-cqrs-event-sourcing.md"}, {"2.9", "09-serverless.md"},
                {"2.10", "10-evolution.md"}};
        for (String[] kv : c) {
            CHAPTERS.put(kv[0], kv[1]);
        }
    }

    static final String[][] DEMOS = {
            {"社区团购小程序（4 个后端，计划一年内扩到 10 个城市）", "n,y,y,n,y,n"},
            {"成长期电商（28 人，4 个小组，地基未齐）", "y,y,n,y,y,n,y,y"},
            {"大型电商平台（90 人，要接老 ERP）", "y,y,y,y,y,y,y,y,y"},
    };

    // ---------------------------------------------------------------- 走树

    /** 答案来源：交互输入，或者 --answers 给的列表 */
    static final class Answers {
        private final List<String> preset;
        private int i;
        private BufferedReader in;

        Answers(List<String> preset) {
            this.preset = preset;
        }

        boolean ask(String text) throws IOException {
            if (preset == null) {
                if (in == null) {
                    in = new BufferedReader(new InputStreamReader(System.in, StandardCharsets.UTF_8));
                }
                while (true) {
                    System.out.print("  " + text + "（y/n）：");
                    System.out.flush();
                    String line = in.readLine();
                    if (line == null) {
                        throw new IllegalStateException("输入提前结束了");
                    }
                    String raw = line.trim().toLowerCase();
                    if (List.of("y", "yes", "是", "n", "no", "否").contains(raw)) {
                        return List.of("y", "yes", "是").contains(raw);
                    }
                    System.out.println("  请输入 y 或 n");
                }
            }
            if (i >= preset.size()) {
                fail("答案不够：第 " + (i + 1) + " 个问题「" + text + "」没有答案");
            }
            String raw = preset.get(i).trim().toLowerCase();
            i++;
            System.out.println("  " + text);           // 非交互模式：把问题也打出来，输出才完整
            if (!raw.equals("y") && !raw.equals("n")) {
                fail("答案只能是 y 或 n，第 " + i + " 个是「" + raw + "」");
            }
            return raw.equals("y");
        }
    }

    static void fail(String msg) {
        System.err.println(msg);
        System.exit(1);
    }

    static String yn(boolean b) {
        return b ? "是" : "否";
    }

    /** 走一遍树，返回推荐组合 */
    static Map<String, String> walk(Answers answers) throws IOException {
        String line = "=".repeat(72);
        System.out.println(line);
        System.out.println("【第一部分：部署形态】系统打成几个包、跑成几个进程？");
        System.out.println(line);
        String node = START;
        int n = 1;
        while (TREE.containsKey(node)) {
            Question q = TREE.get(node);
            boolean ans = answers.ask("Q" + n + " " + q.text());
            System.out.println("      → " + yn(ans) + "：" + (ans ? q.yesWhy() : q.noWhy()));
            node = ans ? q.yes() : q.no();
            n++;
        }
        Leaf leaf = LEAVES.get(node);

        System.out.println();
        System.out.println(line);
        System.out.println("【第二部分：叠加的工具】这些不是台阶，哪一级都能局部用");
        System.out.println(line);
        Map<String, String> picks = new LinkedHashMap<>();
        SLOTS.forEach(s -> picks.put(s, ""));
        picks.put("部署形态", leaf.deploy());
        Set<String> saidYes = new HashSet<>();
        for (Addon add : ADDONS) {
            if (!add.needs().isEmpty() && !saidYes.contains(add.needs())) {
                continue;
            }
            boolean ans = answers.ask("Q" + n + " " + add.text());
            if (ans) {
                saidYes.add(add.key());
                String pick = add.yesPick();
                if (add.key().equals("event")) {
                    // 同一个「事件驱动」，单体里和多个服务之间用的工具不一样
                    pick += "，用" + (leaf.distributed() ? " Kafka 或 RabbitMQ" : "进程内事件（Spring 事件 / Spring Modulith）");
                }
                System.out.println("      → 是：" + pick + "。" + add.why());
                // 事件溯源是叠加在 CQRS 上的，所以接在后面；其他项直接填进自己那一栏
                picks.put(add.slot(), add.needs().isEmpty() ? pick : picks.get(add.slot()) + "；" + pick);
            } else {
                System.out.println("      → 否：" + (add.noPick().isEmpty() ? "不需要" : add.noPick()));
                if (!add.noPick().isEmpty() && picks.get(add.slot()).isEmpty()) {
                    picks.put(add.slot(), add.noPick());
                }
            }
            n++;
        }

        System.out.println();
        System.out.println("【推荐组合】");
        SLOTS.forEach(s -> System.out.println("  " + s + "：" + picks.get(s)));
        System.out.println("\n【怎么落地】\n  " + leaf.detail());
        System.out.println("\n【什么时候回来再走一遍】\n  " + leaf.revisit());

        // 从推荐组合里找出提到的小节号，按章节顺序列出
        Set<String> mentioned = new HashSet<>();
        Matcher m = Pattern.compile("2\\.\\d+").matcher(String.join("", picks.values()) + leaf.detail());
        while (m.find()) {
            mentioned.add(m.group());
        }
        System.out.println("\n【相关章节】");
        CHAPTERS.forEach((sec, file) -> {
            if (mentioned.contains(sec)) {
                System.out.println("  " + sec + " → chapters/02-macro/" + file);
            }
        });
        System.out.println();
        return picks;
    }

    /** 打印 mermaid 源码，可以直接贴进 Markdown */
    static void printTree() {
        System.out.println("flowchart TD");
        TREE.forEach((id, q) -> System.out.println("    " + id + "{\"" + q.text().split("？")[0] + "？\"}"));
        LEAVES.forEach((id, leaf) -> System.out.println("    " + id + "[\"" + leaf.deploy() + "\"]"));
        TREE.forEach((id, q) -> {
            System.out.println("    " + id + " -->|是| " + q.yes());
            System.out.println("    " + id + " -->|否| " + q.no());
        });
        System.out.println("    addons[\"叠加工具：哪种部署形态都能局部用\"]");
        LEAVES.keySet().forEach(id -> System.out.println("    " + id + " --> addons"));
        for (Addon add : ADDONS) {
            String src = add.needs().isEmpty() ? "addons" : add.needs();   // 事件溯源挂在 CQRS 下面
            System.out.println("    " + src + " -.->|\"" + add.text().split("？")[0] + "？\"| " + add.key()
                    + "[\"" + add.yesPick() + "\"]");
        }
    }

    public static void main(String[] args) throws IOException {
        List<String> argv = Arrays.asList(args);
        if (argv.contains("--print-tree")) {
            printTree();
            return;
        }
        if (argv.contains("--demo")) {
            List<Object[]> rows = new ArrayList<>();
            for (String[] demo : DEMOS) {
                System.out.println("#".repeat(72));
                System.out.println("# " + demo[0] + "　答案：" + demo[1]);
                System.out.println("#".repeat(72));
                rows.add(new Object[]{demo[0], walk(new Answers(Arrays.asList(demo[1].split(","))))});
            }
            System.out.println("=".repeat(72));
            System.out.println("对比");
            System.out.println("=".repeat(72));
            for (Object[] row : rows) {
                System.out.println("■ " + row[0]);
                @SuppressWarnings("unchecked")
                Map<String, String> picks = (Map<String, String>) row[1];
                SLOTS.forEach(s -> System.out.println("    " + s + "：" + picks.get(s)));
            }
            return;
        }
        int i = argv.indexOf("--answers");
        if (i >= 0) {
            if (i + 1 >= argv.size()) {
                fail("--answers 后面要跟答案，比如 --answers n,y,y,n,y,n");
            }
            walk(new Answers(Arrays.asList(argv.get(i + 1).split(","))));
            return;
        }
        System.out.println("回答每个问题，输入 y 或 n。\n");
        walk(new Answers(null));
    }
}
