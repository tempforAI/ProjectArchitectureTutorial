import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.*;

/**
 * 工具选型小助手（第 4 章 4.11 节配套），和 Python 版功能、输出完全一致。
 *
 * 把 4.1 到 4.10 节讲过的工具，整理成「遇到什么问题 → 先考虑什么 → 什么时候别用」，
 * 再按你系统所处的阶段，告诉你哪些现在就该上、哪些可以先缓一缓。
 *
 * 用法（JDK 17+，单文件直接运行，不需要 Maven）：
 *   java ToolSelector.java                      交互式问答
 *   java ToolSelector.java table                打印选型总表
 *   java ToolSelector.java stage                打印各阶段的工具清单
 *   java ToolSelector.java search 慢            按关键词查
 *   java ToolSelector.java ask 2 yynnynnnnynynnynn   非交互：阶段 2，按顺序回答每个问题（y 是 / n 否 / - 跳过）
 *
 * 数据在 ../tools.tsv，Java 版和 Python 版共用。
 */
public class ToolSelector {

    static final Path DATA = Path.of("..", "tools.tsv");

    static final Map<Integer, String> STAGES = new LinkedHashMap<>();

    static {
        STAGES.put(1, "小面馆：单体应用，一两台机器");
        STAGES.put(2, "大餐厅：拆成几个服务");
        STAGES.put(3, "连锁店：几十个服务，要弹性");
    }

    /**
     * 一条选型数据。stage 是「最早在哪个阶段值得引入」，early 是「还没到这个阶段时用什么更简单的办法」。
     */
    record Tool(String key, String area, int stage, String problem, String first,
                String alternatives, String avoid, String early, String section) {
    }

    static List<Tool> load(Path path) throws IOException {
        List<Tool> tools = new ArrayList<>();
        List<String> lines = Files.readAllLines(path, StandardCharsets.UTF_8).stream()
                .filter(l -> !l.isEmpty() && !l.startsWith("#")).toList();
        for (String line : lines.subList(1, lines.size())) {      // 第一行是表头
            String[] f = line.split("\t", -1);
            tools.add(new Tool(f[0], f[1], Integer.parseInt(f[2]), f[3], f[4], f[5], f[6], f[7], f[8]));
        }
        return tools;
    }

    // ---------- 中文对齐：中文字符占两个英文字符的宽度 ----------
    static int width(String s) {
        return s.codePoints().map(c -> c >= 0x1100 ? 2 : 1).sum();
    }

    static String pad(String s, int w) {
        return s + " ".repeat(Math.max(0, w - width(s)));
    }

    // ---------- 四种模式 ----------
    static void printTable(List<Tool> tools) {
        String area = null;
        for (Tool t : tools) {
            if (!t.area().equals(area)) {
                area = t.area();
                System.out.println("\n【" + area + "】");
            }
            System.out.println("  问题：" + t.problem());
            System.out.println("    先考虑：" + t.first() + "    备选：" + t.alternatives());
            System.out.println("    别用：" + t.avoid());
        }
    }

    static void printStages(List<Tool> tools) {
        STAGES.forEach((stage, desc) -> {
            System.out.println("\n阶段 " + stage + "  " + desc);
            Set<String> seen = new HashSet<>();
            for (Tool t : tools) {
                if (t.stage() == stage && seen.add(t.first())) {   // 同一个工具解决多个问题时只列一次
                    System.out.println("  + " + pad(t.first(), 40) + t.area());
                }
            }
        });
        System.out.println("\n说明：每个阶段在前一阶段的基础上增加，「+」表示这个阶段新引入的工具。");
    }

    static void search(List<Tool> tools, String keyword) {
        String k = keyword.toLowerCase();
        List<Tool> hits = tools.stream()
                .filter(t -> (t.problem() + t.first() + t.alternatives() + t.area()).toLowerCase().contains(k))
                .toList();
        System.out.println("包含「" + keyword + "」的条目：" + hits.size() + " 个");
        for (Tool t : hits) {
            System.out.println("  - " + t.problem() + "\n      → " + t.first() + "（详见 " + t.section() + "）");
        }
    }

    static void recommend(List<Tool> tools, int stage, List<String> answers) {
        List<Tool> now = new ArrayList<>();
        List<Tool> later = new ArrayList<>();
        for (int i = 0; i < Math.min(tools.size(), answers.size()); i++) {
            if (!answers.get(i).equals("y")) {
                continue;
            }
            Tool t = tools.get(i);
            // 有这个症状，但系统还没到该引入这个工具的阶段：先用更简单的办法
            (t.stage() <= stage ? now : later).add(t);
        }

        System.out.println("\n你的系统：阶段 " + stage + "（" + STAGES.get(stage) + "）");
        System.out.println("\n=== 现在就值得引入（" + now.size() + " 项）===");
        for (Tool t : now) {
            System.out.println("  [" + t.area() + "] " + t.first());
            System.out.println("      因为：" + t.problem());
            System.out.println("      慎用：" + t.avoid());
            System.out.println("      详见：chapters/04-tools/" + t.section());
        }
        System.out.println("\n=== 有这个问题，但可以先缓一缓（" + later.size() + " 项）===");
        for (Tool t : later) {
            System.out.println("  [" + t.area() + "] " + t.first() + "：一般到阶段 " + t.stage() + " 才值得");
            System.out.println("      先这样做：" + t.early());
        }
        if (now.isEmpty() && later.isEmpty()) {
            System.out.println("\n  没有选中任何问题。没有问题就不要引入新工具，这本身就是最好的架构决策。");
        }
        long skipped = answers.stream().filter(a -> !a.equals("y") && !a.equals("n")).count();
        if (skipped > 0) {
            System.out.println("\n（有 " + skipped + " 个问题被跳过）");
        }
    }

    static void interactive(List<Tool> tools) {
        Scanner in = new Scanner(System.in, StandardCharsets.UTF_8);
        System.out.println("先选你的系统处在哪个阶段：");
        STAGES.forEach((k, v) -> System.out.println("  " + k + ". " + v));
        int stage = 0;
        while (!STAGES.containsKey(stage)) {
            System.out.print("输入 1、2 或 3：");
            String raw = in.hasNextLine() ? in.nextLine().trim() : "1";
            stage = raw.matches("\\d+") ? Integer.parseInt(raw) : 0;
        }
        System.out.println("\n下面每个问题回答 y（是）或 n（否），直接回车表示跳过，输入 q 提前结束。");
        List<String> answers = new ArrayList<>();
        for (int i = 0; i < tools.size(); i++) {
            System.out.printf("%2d/%d %s ", i + 1, tools.size(), tools.get(i).problem());
            String raw = in.hasNextLine() ? in.nextLine().trim().toLowerCase() : "q";
            if (raw.equals("q")) {
                break;
            }
            answers.add(raw.equals("y") || raw.equals("n") ? raw : "-");
        }
        recommend(tools, stage, answers);
    }

    public static void main(String[] args) throws IOException {
        List<Tool> tools = load(DATA);
        String mode = args.length > 0 ? args[0] : "interactive";
        switch (mode) {
            case "table" -> printTable(tools);
            case "stage" -> printStages(tools);
            case "search" -> {
                if (args.length > 1) search(tools, args[1]);
            }
            case "ask" -> {
                if (args.length > 2) {
                    recommend(tools, Integer.parseInt(args[1]), Arrays.asList(args[2].toLowerCase().split("")));
                }
            }
            case "interactive" -> interactive(tools);
            default -> System.out.println("用法见文件开头的注释");
        }
    }
}
