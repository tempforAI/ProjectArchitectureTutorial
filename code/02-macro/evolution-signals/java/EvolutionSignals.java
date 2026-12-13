import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

/**
 * 架构演进信号打分器：现在该不该从单体走向微服务？先拆哪个模块？
 *
 * 它从两个方向给你的项目打分：
 *   拆分压力（0 到 100）：现在的单体让你有多痛。人多、发布排队、构建慢、流量差异大、一个模块拖垮全站……
 *   拆分准备度（0 到 100）：你有没有能力承受微服务的代价。CI/CD、监控、容器化、运维、模块边界……
 * 两个分数组合起来，落在四个象限之一，给出建议和理由；再给每个模块打一个「适合先拆出去」的分。
 *
 * 用法（JDK 17+，不需要 Maven，单文件直接运行）：
 *   java EvolutionSignals.java ../profiles/growing.properties
 *   java EvolutionSignals.java ../profiles/startup.properties ../profiles/growing.properties ../profiles/large.properties
 *   java EvolutionSignals.java --interactive
 *
 * 分数和阈值是经验值，用来引导讨论，不是标准答案。和 Python 版的规则完全一致。
 */
public class EvolutionSignals {
    // 拆分压力 / 准备度的分界线
    static final int PRESSURE_LOW = 35, PRESSURE_HIGH = 60, READY = 65;

    record Module(String name, int changes, List<String> depends, double traffic, String owner, String note) {}

    record Signal(String label, int points, int maxPoints, String reason) {}

    record Ranked(Module module, int score, List<String> reasons) {}

    static final class Profile {
        String name = "未命名项目";
        final Map<String, String> values = new LinkedHashMap<>();
        final List<Module> modules = new ArrayList<>();

        double num(String key, double def) {
            String v = values.get(key);
            return v == null || v.isBlank() ? def : Double.parseDouble(v.trim());
        }

        double num(String key) {
            return num(key, 0);
        }

        boolean yes(String key) {
            String v = values.getOrDefault(key, "no").trim().toLowerCase();
            return List.of("yes", "y", "true", "1", "是").contains(v);
        }
    }

    // ------------------------------------------------------------------ 读画像

    static Profile load(String path) throws IOException {
        Profile p = new Profile();
        for (String raw : Files.readAllLines(Path.of(path), StandardCharsets.UTF_8)) {
            String line = raw.split("#", 2)[0].trim();
            if (line.isEmpty() || !line.contains("=")) {
                continue;
            }
            String key = line.substring(0, line.indexOf('=')).trim();
            String value = line.substring(line.indexOf('=') + 1).trim();
            if (key.equals("module")) {
                String[] parts = Arrays.copyOf(value.split("\\|", -1), 6);
                for (int i = 0; i < parts.length; i++) {
                    parts[i] = parts[i] == null ? "" : parts[i].trim();
                }
                List<String> deps = Arrays.stream(parts[2].split(",")).map(String::trim).filter(s -> !s.isEmpty()).toList();
                p.modules.add(new Module(parts[0], parts[1].isEmpty() ? 0 : Integer.parseInt(parts[1]), deps,
                        parts[3].isEmpty() ? 1 : Double.parseDouble(parts[3]), parts[4], parts[5]));
            } else if (key.equals("name")) {
                p.name = value;
            } else {
                p.values.put(key, value);
            }
        }
        return p;
    }

    /** 交互模式：一问一答。直接回车就用括号里的默认值 */
    static Profile ask() throws IOException {
        String[][] questions = {
                {"name", "项目名字", "我的项目"},
                {"team_size", "后端开发一共几个人", "20"},
                {"teams", "能独立交付的小组有几个", "3"},
                {"deploys_per_week", "现在每周实际发布几次", "1"},
                {"desired_deploys_per_week", "业务希望每周能发布几次", "5"},
                {"release_conflicts_per_month", "每月因为别人的改动导致发布被拖延或回滚几次", "3"},
                {"build_minutes", "一次完整构建加测试要几分钟", "20"},
                {"cross_module_change_ratio", "一个需求要同时改两个以上模块的比例（0 到 1）", "0.3"},
                {"boundary_violations", "跨模块直接调内部类、直接查别人表的地方有几处", "5"},
                {"whole_system_incidents_per_quarter", "每季度一个模块出问题拖垮整个系统几次", "1"},
                {"peak_traffic_ratio", "最忙模块峰值流量是最闲模块的几倍", "10"},
                {"has_ci_cd", "有自动化构建、测试、发布流水线吗（yes/no）", "no"},
                {"has_monitoring", "有集中日志、指标、链路追踪吗（yes/no）", "no"},
                {"has_containers", "应用容器化、能自动化部署吗（yes/no）", "no"},
                {"ops_engineers", "专职运维或平台工程师有几个", "0"},
                {"on_call", "有值班制度吗（yes/no）", "no"},
                {"domain_stable", "业务边界稳定吗，半年内大方向不变（yes/no）", "yes"},
        };
        BufferedReader in = new BufferedReader(new InputStreamReader(System.in, StandardCharsets.UTF_8));
        Profile p = new Profile();
        System.out.println("回答下面的问题，直接回车使用括号里的默认值。\n");
        for (String[] q : questions) {
            System.out.print(q[1] + "（" + q[2] + "）：");
            String line = in.readLine();
            String answer = line == null || line.isBlank() ? q[2] : line.trim();
            if (q[0].equals("name")) {
                p.name = answer;
            } else {
                p.values.put(q[0], answer);
            }
        }
        return p;
    }

    // ------------------------------------------------------------------ 打分

    static String n(double d) {
        return d == Math.rint(d) ? String.valueOf((long) d) : String.valueOf(d);
    }

    /** 拆分压力：现在的单体让你有多痛 */
    static List<Signal> pressure(Profile p) {
        List<Signal> s = new ArrayList<>();
        double team = p.num("team_size");
        s.add(new Signal("团队规模", team >= 30 ? 15 : team >= 15 ? 8 : 0, 15,
                n(team) + " 人在同一个代码库里" + (team >= 15 ? "，合并冲突和沟通成本明显上升" : "，一个代码库完全管得过来")));
        double teams = p.num("teams");
        s.add(new Signal("独立小组数", teams >= 4 ? 12 : teams >= 3 ? 6 : 0, 12,
                n(teams) + " 个小组" + (teams >= 3 ? "，各自想按自己的节奏发布" : "，协调成本不高")));
        double conflicts = p.num("release_conflicts_per_month");
        s.add(new Signal("发布互相拖累", conflicts >= 4 ? 15 : conflicts >= 2 ? 8 : 0, 15,
                "每月 " + n(conflicts) + " 次发布因为别人的改动被拖延或回滚"));
        double actual = Math.max(p.num("deploys_per_week"), 0.1), desired = p.num("desired_deploys_per_week");
        s.add(new Signal("发布频率跟不上", desired / actual >= 3 ? 12 : 0, 12,
                "想每周发 " + n(desired) + " 次，实际只能发 " + n(p.num("deploys_per_week")) + " 次"));
        double build = p.num("build_minutes");
        s.add(new Signal("构建太慢", build >= 30 ? 10 : build >= 15 ? 5 : 0, 10, "一次构建加测试 " + n(build) + " 分钟"));
        double ratio = p.num("peak_traffic_ratio", 1);
        s.add(new Signal("流量差异大", ratio >= 20 ? 16 : ratio >= 8 ? 8 : 0, 16,
                "最忙模块的峰值是最闲模块的 " + n(ratio) + " 倍" + (ratio >= 8 ? "，整体扩容很浪费" : "")));
        double incidents = p.num("whole_system_incidents_per_quarter");
        s.add(new Signal("故障互相拖累", incidents >= 2 ? 10 : incidents >= 1 ? 5 : 0, 10,
                "每季度 " + n(incidents) + " 次一个模块出问题拖垮全站"));
        List<Module> special = p.modules.stream().filter(m -> !m.note().isEmpty()).toList();
        s.add(new Signal("特殊技术或合规需求", Math.min(10, 5 * special.size()), 10, special.isEmpty() ? "没有模块有特殊要求"
                : special.stream().map(m -> m.name() + "（" + m.note() + "）").collect(Collectors.joining("、"))));
        return s;
    }

    /** 拆分准备度：你有没有能力承受微服务的代价 */
    static List<Signal> readiness(Profile p) {
        List<Signal> s = new ArrayList<>();
        s.add(new Signal("CI/CD 流水线", p.yes("has_ci_cd") ? 20 : 0, 20,
                p.yes("has_ci_cd") ? "有" : "没有。服务一多，手工发布会是灾难"));
        s.add(new Signal("日志、指标、链路追踪", p.yes("has_monitoring") ? 20 : 0, 20,
                p.yes("has_monitoring") ? "有" : "没有。一个请求跨五个服务，出了问题没法查"));
        s.add(new Signal("容器化、自动化部署", p.yes("has_containers") ? 12 : 0, 12, p.yes("has_containers") ? "有" : "没有"));
        double ops = p.num("ops_engineers");
        s.add(new Signal("运维 / 平台工程师", ops >= 2 ? 10 : ops >= 1 ? 5 : 0, 10, n(ops) + " 人"));
        s.add(new Signal("值班制度", p.yes("on_call") ? 5 : 0, 5, p.yes("on_call") ? "有" : "没有"));
        double cross = p.num("cross_module_change_ratio", 1);
        s.add(new Signal("模块耦合度低", cross <= 0.2 ? 15 : cross <= 0.35 ? 7 : 0, 15,
                Math.round(cross * 100) + "% 的需求要同时改多个模块" + (cross <= 0.35 ? "" : "，边界还没划清，拆了就是分布式单体")));
        double violations = p.num("boundary_violations");
        s.add(new Signal("模块边界干净", violations <= 2 ? 10 : violations <= 5 ? 4 : 0, 10,
                n(violations) + " 处跨模块直接调用或直接查表"));
        s.add(new Signal("业务边界稳定", p.yes("domain_stable") ? 8 : 0, 8,
                p.yes("domain_stable") ? "稳定" : "还在变。边界没定就拆，以后要反复合并重拆"));
        return s;
    }

    static String[] verdict(int pressure, int readiness) {
        if (pressure < PRESSURE_LOW) {
            return new String[]{"保持单体", "单体还没让你痛，现在拆分只会让你更慢。把它整理成模块化单体（2.3 节），"
                    + "给每个模块划清边界，为将来留好退路。"};
        }
        if (pressure < PRESSURE_HIGH) {
            return readiness < READY
                    ? new String[]{"模块化单体 + 补地基", "已经开始痛了，但还没到非拆不可。先在单体内部划清模块边界，"
                    + "同时把下面缺的基础设施补上。"}
                    : new String[]{"模块化单体为主，试点拆一个", "可以挑排名第一的候选模块，用绞杀者模式试点拆出去，"
                    + "跑顺了再决定要不要继续。其余保持模块化单体。"};
        }
        return readiness < READY
                ? new String[]{"先补地基，再拆", "单体已经很痛了，但地基没打好。直接拆会得到一个更难维护的分布式单体。"
                + "先补齐下面的缺失项，同时把模块边界理清；补齐之前最多拆一个试点。"}
                : new String[]{"可以渐进拆分", "压力大，准备也够了。按下面的候选顺序，用绞杀者模式一个一个拆，"
                + "每拆一个都观察一段时间，别一次拆完。"};
    }

    /** 给每个模块打「适合先拆出去」的分 */
    static List<Ranked> rank(Profile p) {
        List<Ranked> ranked = new ArrayList<>();
        if (p.modules.isEmpty()) {
            return ranked;
        }
        double maxTraffic = p.modules.stream().mapToDouble(Module::traffic).max().orElse(1);
        int maxChanges = Math.max(1, p.modules.stream().mapToInt(Module::changes).max().orElse(1));
        Map<String, Long> teamCount = p.modules.stream().collect(Collectors.groupingBy(Module::owner, Collectors.counting()));
        for (Module m : p.modules) {
            long depsIn = p.modules.stream().filter(o -> o.depends().contains(m.name())).count();
            int depsOut = m.depends().size();
            List<String> reasons = new ArrayList<>();
            int independence = (int) Math.round(30 / (1 + 0.6 * (depsIn + depsOut)));
            reasons.add("依赖 " + depsOut + " 个模块、被 " + depsIn + " 个模块依赖（独立性 " + independence + "/30）");
            int traffic = (int) Math.round(25 * m.traffic() / maxTraffic);
            if (traffic >= 12) {
                reasons.add("流量占比高，适合单独扩容（" + traffic + "/25）");
            }
            int change = (int) Math.round(20.0 * m.changes() / maxChanges);
            if (change >= 10) {
                reasons.add("改动频繁，独立发布收益大（" + change + "/20）");
            }
            int special = m.note().isEmpty() ? 0 : 15;
            if (special > 0) {
                reasons.add("特殊要求：" + m.note() + "（15/15）");
            }
            int own = teamCount.get(m.owner()) == 1 && teamCount.size() > 1 ? 10 : 0;
            if (own > 0) {
                reasons.add("由「" + m.owner() + "」单独负责，拆出去后归属清楚（10/10）");
            }
            if (depsIn >= 2) {
                reasons.add("注意：被 " + depsIn + " 个模块依赖，拆出去后这些调用都变成网络调用，建议往后放");
            }
            ranked.add(new Ranked(m, independence + traffic + change + special + own, reasons));
        }
        ranked.sort(Comparator.comparingInt(Ranked::score).reversed());
        return ranked;
    }

    // ------------------------------------------------------------------ 输出

    /** 按显示宽度补空格：一个汉字占两格，这样对比表才能对齐 */
    static String pad(String text, int width) {
        int w = text.codePoints().map(c -> Character.UnicodeScript.of(c) == Character.UnicodeScript.HAN
                || (c >= 0xFF00 && c <= 0xFFEF) || (c >= 0x3000 && c <= 0x303F) ? 2 : 1).sum();
        return text + " ".repeat(Math.max(0, width - w));
    }

    static String bar(int points, int max) {
        int filled = max == 0 ? 0 : (int) Math.round(10.0 * points / max);
        return "█".repeat(filled) + "·".repeat(10 - filled);
    }

    static void printSignals(List<Signal> list) {
        for (Signal x : list) {
            System.out.printf("  %s %2d/%-2d %s：%s%n", bar(x.points(), x.maxPoints()), x.points(), x.maxPoints(),
                    x.label(), x.reason());
        }
    }

    static Object[] report(Profile p) {
        List<Signal> ps = pressure(p), rs = readiness(p);
        int pressure = ps.stream().mapToInt(Signal::points).sum();
        int readiness = rs.stream().mapToInt(Signal::points).sum();
        String[] v = verdict(pressure, readiness);
        String line = "=".repeat(72);

        System.out.println(line);
        System.out.println("项目：" + p.name);
        System.out.println(line);
        System.out.printf("%n【拆分压力】%d / 100　　现在的单体让你有多痛%n", pressure);
        printSignals(ps);
        System.out.printf("%n【拆分准备度】%d / 100　　能不能承受微服务的代价%n", readiness);
        printSignals(rs);

        System.out.println("\n【结论】" + v[0]);
        System.out.println("  " + v[1]);
        List<Signal> missing = rs.stream().filter(x -> x.points() < x.maxPoints())
                .sorted(Comparator.comparingInt(x -> x.points() - x.maxPoints())).limit(4).toList();
        if (pressure >= PRESSURE_LOW && !missing.isEmpty()) {
            System.out.println("\n【先补这些】");
            missing.forEach(x -> System.out.printf("  - %s（%d/%d）：%s%n", x.label(), x.points(), x.maxPoints(), x.reason()));
        }

        List<Ranked> ranked = rank(p);
        if (!ranked.isEmpty() && pressure >= PRESSURE_LOW) {
            System.out.println("\n【先拆哪个】适合先拆出去的模块排名（独立性、流量、改动频率、特殊要求、归属）");
            for (int i = 0; i < Math.min(3, ranked.size()); i++) {
                Ranked r = ranked.get(i);
                System.out.printf("  %d. %s　%d 分%n", i + 1, r.module().name(), r.score());
                r.reasons().forEach(x -> System.out.println("       - " + x));
            }
            Ranked last = ranked.get(ranked.size() - 1);
            System.out.printf("  最不适合先拆：%s（%d 分）%n", last.module().name(), last.score());
        }
        if (pressure >= PRESSURE_HIGH && readiness >= READY && !ranked.isEmpty()) {
            String first = ranked.get(0).module().name();
            System.out.println("\n【怎么拆】绞杀者模式，一次只动一个模块");
            System.out.println("  1. 在单体前面放一个网关，所有请求先经过它（此时全部转发给单体）");
            System.out.println("  2. 把「" + first + "」做成新服务，数据先双写或同步，单体里的老代码先不删");
            System.out.println("  3. 网关按比例把「" + first + "」的流量切到新服务：1% → 10% → 50% → 100%，随时能切回");
            System.out.println("  4. 稳定运行一段时间后，删掉单体里的「" + first + "」代码和表，再开始下一个");
        }
        System.out.println();
        return new Object[]{pressure, readiness, v[0]};
    }

    public static void main(String[] args) throws IOException {
        if (args.length == 0 || args[0].equals("-h") || args[0].equals("--help")) {
            System.out.println("用法：java EvolutionSignals.java <画像文件>... 或 java EvolutionSignals.java --interactive");
            return;
        }
        if (args[0].equals("--interactive")) {
            report(ask());
            return;
        }
        List<Object[]> rows = new ArrayList<>();
        for (String path : args) {
            Profile p = load(path);
            Object[] r = report(p);
            rows.add(new Object[]{p.name, r[0], r[1], r[2]});
        }
        if (rows.size() > 1) {
            System.out.println("=".repeat(72));
            System.out.println("对比");
            System.out.println("=".repeat(72));
            for (Object[] r : rows) {
                System.out.printf("  %s 压力 %3d　准备度 %3d　→ %s%n", pad((String) r[0], 36), r[1], r[2], r[3]);
            }
        }
    }
}
