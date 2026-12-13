import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Deque;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Scanner;
import java.util.Set;
import java.util.TreeSet;
import java.util.stream.Collectors;

/**
 * 3.7 模块级决策树（Java 版，单文件，JDK 17+ 直接运行）。
 *
 * 树的内容写在上一级目录的 decision-tree.txt，和 Python 版读的是同一份。
 * 改决策树只改文本文件，不改代码：这就是 3.4 节「查表代替分支」。
 *
 *   java DecisionTree.java                 交互式问答（输入序号；b 返回；q 退出）
 *   java DecisionTree.java --answers 1,2,1 按答案直接走到结论
 *   java DecisionTree.java --list          列出每个结论和到达它的答案
 *   java DecisionTree.java --check         检查树的结构
 *   java DecisionTree.java --self-test     用 ../scenarios.txt 里的典型场景自测
 */
public class DecisionTree {

    static final List<String> LEAF_FIELDS = List.of("为什么", "代价", "别过头", "参考", "代码");
    static final List<String> REQUIRED_LEAF_FIELDS = List.of("为什么", "代价", "别过头", "参考");

    record Option(String text, String target) {
    }

    static final class Node {
        final String id;
        String question = "";
        final List<Option> options = new ArrayList<>();
        String conclusion = "";
        final Map<String, String> fields = new LinkedHashMap<>();

        Node(String id) {
            this.id = id;
        }

        boolean isLeaf() {
            return !conclusion.isEmpty();
        }
    }

    record Tree(String start, Map<String, Node> nodes) {
    }

    record Step(String question, String answer) {
    }

    record Result(List<Step> trail, Node leaf) {
    }

    // ------------------------------------------------------------------ 读文件

    static Tree load(Path path) throws IOException {
        Map<String, Node> nodes = new LinkedHashMap<>();
        Node current = null;
        String lastKey = null;
        int lineNo = 0;
        for (String raw : Files.readAllLines(path, StandardCharsets.UTF_8)) {
            lineNo++;
            String line = raw.strip();
            if (line.isEmpty() || line.startsWith("#")) {
                continue;
            }
            if (line.startsWith("[") && line.endsWith("]")) {
                String id = line.substring(1, line.length() - 1).strip();
                if (nodes.containsKey(id)) {
                    throw new IllegalArgumentException("第 " + lineNo + " 行：节点 " + id + " 重复定义");
                }
                current = new Node(id);
                nodes.put(id, current);
                lastKey = null;
                continue;
            }
            if (current == null) {
                throw new IllegalArgumentException("第 " + lineNo + " 行：在任何 [节点] 之前出现了内容");
            }
            if (line.startsWith("问：")) {
                current.question = line.substring(2).strip();
            } else if (line.startsWith("- ")) {
                int arrow = line.lastIndexOf("->");
                if (arrow < 0) {
                    throw new IllegalArgumentException("第 " + lineNo + " 行：选项缺少 -> 目标");
                }
                current.options.add(new Option(line.substring(2, arrow).strip(), line.substring(arrow + 2).strip()));
            } else if (line.startsWith("结论：")) {
                current.conclusion = line.substring(3).strip();
            } else {
                int colon = line.indexOf('：');
                String key = colon > 0 ? line.substring(0, colon) : "";
                if (LEAF_FIELDS.contains(key)) {
                    current.fields.put(key, line.substring(colon + 1).strip());
                    lastKey = key;
                } else if (lastKey != null) { // 续行
                    current.fields.merge(lastKey, line, String::concat);
                } else {
                    throw new IllegalArgumentException("第 " + lineNo + " 行：看不懂这一行：" + line);
                }
            }
        }
        if (nodes.isEmpty()) {
            throw new IllegalArgumentException("决策树是空的");
        }
        return new Tree(nodes.keySet().iterator().next(), nodes);
    }

    // ------------------------------------------------------------------ 检查结构

    static List<String> validate(Tree tree) {
        List<String> errors = new ArrayList<>();
        for (Node node : tree.nodes().values()) {
            if (node.isLeaf() && !node.question.isEmpty()) {
                errors.add(node.id + "：既是问题又是结论");
            }
            if (!node.isLeaf()) {
                if (node.question.isEmpty()) errors.add(node.id + "：缺少「问：」");
                if (node.options.size() < 2) errors.add(node.id + "：问题至少要有两个选项");
                for (Option o : node.options) {
                    if (!tree.nodes().containsKey(o.target())) {
                        errors.add(node.id + "：选项指向不存在的节点 " + o.target());
                    }
                }
            } else {
                for (String key : REQUIRED_LEAF_FIELDS) {
                    if (node.fields.getOrDefault(key, "").isEmpty()) {
                        errors.add(node.id + "：结论缺少「" + key + "」");
                    }
                }
            }
        }
        Set<String> seen = new HashSet<>();
        dfs(tree, tree.start(), new ArrayDeque<>(), seen, errors);
        for (String id : tree.nodes().keySet()) {
            if (!seen.contains(id)) errors.add(id + "：从起点走不到");
        }
        return errors;
    }

    private static void dfs(Tree tree, String id, Deque<String> stack, Set<String> seen, List<String> errors) {
        if (stack.contains(id)) {
            List<String> loop = new ArrayList<>(stack);
            java.util.Collections.reverse(loop);
            loop.add(id);
            errors.add("出现环：" + String.join(" -> ", loop));
            return;
        }
        Node node = tree.nodes().get(id);
        if (node == null) return;
        seen.add(id);
        stack.push(id);
        for (Option o : node.options) dfs(tree, o.target(), stack, seen, errors);
        stack.pop();
    }

    // ------------------------------------------------------------------ 走树

    static Result walk(Tree tree, List<Integer> answers) {
        Node node = tree.nodes().get(tree.start());
        List<Step> trail = new ArrayList<>();
        for (int i = 0; i < answers.size(); i++) {
            int answer = answers.get(i);
            if (node.isLeaf()) {
                throw new IllegalArgumentException("第 " + (i + 1) + " 个答案多余：已经到结论「" + node.conclusion + "」了");
            }
            if (answer < 1 || answer > node.options.size()) {
                throw new IllegalArgumentException("第 " + (i + 1) + " 个答案 " + answer + " 超出范围，这一题只有 "
                        + node.options.size() + " 个选项");
            }
            Option o = node.options.get(answer - 1);
            trail.add(new Step(node.question, o.text()));
            node = tree.nodes().get(o.target());
        }
        if (!node.isLeaf()) {
            throw new IllegalArgumentException("答案不够，还停在问题「" + node.question + "」");
        }
        return new Result(trail, node);
    }

    static Map<String, String> allPaths(Tree tree) {
        Map<String, String> result = new LinkedHashMap<>(); // 答案 -> 结论节点 id
        collect(tree, tree.start(), "", result);
        return result;
    }

    private static void collect(Tree tree, String id, String prefix, Map<String, String> result) {
        Node node = tree.nodes().get(id);
        if (node.isLeaf()) {
            result.put(prefix, id);
            return;
        }
        for (int i = 0; i < node.options.size(); i++) {
            collect(tree, node.options.get(i).target(), prefix.isEmpty() ? "" + (i + 1) : prefix + "," + (i + 1), result);
        }
    }

    static String render(Result r) {
        StringBuilder sb = new StringBuilder("你的回答：\n");
        for (Step s : r.trail()) {
            sb.append("  ").append(s.question()).append("\n    → ").append(s.answer()).append('\n');
        }
        sb.append("\n建议：").append(r.leaf().conclusion).append('\n');
        for (String key : LEAF_FIELDS) {
            String v = r.leaf().fields.getOrDefault(key, "");
            if (!v.isEmpty()) sb.append("  ").append(key).append("：").append(v).append('\n');
        }
        return sb.toString();
    }

    // ------------------------------------------------------------------ 交互

    static void interactive(Tree tree) {
        Scanner in = new Scanner(System.in, StandardCharsets.UTF_8);
        Deque<String> history = new ArrayDeque<>();
        List<Step> trail = new ArrayList<>();
        Node node = tree.nodes().get(tree.start());
        while (!node.isLeaf()) {
            System.out.println();
            System.out.println("【" + (history.size() + 1) + "】" + node.question);
            for (int i = 0; i < node.options.size(); i++) {
                System.out.println("  " + (i + 1) + ". " + node.options.get(i).text());
            }
            System.out.print("选一个序号（b 返回，q 退出）：");
            if (!in.hasNextLine()) return;
            String raw = in.nextLine().strip().toLowerCase();
            if (raw.equals("q")) return;
            if (raw.equals("b")) {
                if (history.isEmpty()) {
                    System.out.println("已经是第一题了。");
                } else {
                    node = tree.nodes().get(history.pop());
                    trail.remove(trail.size() - 1);
                }
                continue;
            }
            int choice;
            try {
                choice = Integer.parseInt(raw);
            } catch (NumberFormatException e) {
                choice = -1;
            }
            if (choice < 1 || choice > node.options.size()) {
                System.out.println("请输入 1 到 " + node.options.size() + " 之间的数字。");
                continue;
            }
            Option o = node.options.get(choice - 1);
            history.push(node.id);
            trail.add(new Step(node.question, o.text()));
            node = tree.nodes().get(o.target());
        }
        System.out.println();
        System.out.print(render(new Result(trail, node)));
    }

    // ------------------------------------------------------------------ 自测

    static int selfTest(Tree tree, Path scenarios) throws IOException {
        int failed = 0;
        int total = 0;
        Set<String> covered = new TreeSet<>();
        for (String raw : Files.readAllLines(scenarios, StandardCharsets.UTF_8)) {
            String line = raw.split("#", 2)[0].strip();
            if (line.isEmpty()) continue;
            String[] parts = line.split("=>");
            List<Integer> answers = new ArrayList<>();
            for (String a : parts[0].strip().split(",")) answers.add(Integer.parseInt(a.strip()));
            String expected = parts[1].strip();
            covered.add(expected);
            total++;
            String actual = walk(tree, answers).leaf().id;
            if (!actual.equals(expected)) {
                failed++;
                System.out.println("✗ " + parts[0].strip() + " 期望 " + expected + "，实际 " + actual);
            }
        }
        Set<String> leaves = tree.nodes().values().stream().filter(Node::isLeaf).map(n -> n.id)
                .collect(Collectors.toCollection(TreeSet::new));
        if (!leaves.equals(covered)) {
            failed++;
            Set<String> missing = new TreeSet<>(leaves);
            missing.removeAll(covered);
            System.out.println("✗ 这些结论没有典型场景：" + missing);
        }
        // 错误答案要给出清楚的提示
        for (List<Integer> bad : List.of(List.of(9), List.of(1), List.of(1, 1, 1))) {
            try {
                walk(tree, bad);
                failed++;
                System.out.println("✗ 错误答案 " + bad + " 没有被拒绝");
            } catch (IllegalArgumentException expectedError) {
                total++;
            }
        }
        System.out.println(failed == 0 ? "✅ 自测通过：" + total + " 项" : "❌ 自测失败 " + failed + " 项");
        return failed == 0 ? 0 : 1;
    }

    // ------------------------------------------------------------------ 入口

    static Path locate(String name) {
        for (Path p : List.of(Path.of(name), Path.of("..", name), Path.of("code/03-module/decision-tree", name))) {
            if (Files.exists(p)) return p;
        }
        throw new IllegalStateException("找不到 " + name + "，请在 decision-tree/java 目录下运行，或用 --tree 指定");
    }

    public static void main(String[] args) throws IOException {
        Path treePath = null;
        String mode = "interactive";
        String answers = null;
        for (int i = 0; i < args.length; i++) {
            switch (args[i]) {
                case "--tree" -> treePath = Path.of(args[++i]);
                case "--answers" -> { mode = "answers"; answers = args[++i]; }
                case "--list" -> mode = "list";
                case "--check" -> mode = "check";
                case "--self-test" -> mode = "self-test";
                default -> {
                    System.out.println("未知参数：" + args[i]);
                    System.exit(2);
                }
            }
        }
        Tree tree = load(treePath != null ? treePath : locate("decision-tree.txt"));
        List<String> errors = validate(tree);
        if (!errors.isEmpty()) {
            System.out.println("决策树有问题：");
            errors.forEach(e -> System.out.println("  " + e));
            System.exit(1);
        }
        switch (mode) {
            case "check" -> {
                long leaves = tree.nodes().values().stream().filter(Node::isLeaf).count();
                System.out.printf("结构正常：%d 个问题，%d 个结论，%d 条路径%n",
                        tree.nodes().size() - leaves, leaves, allPaths(tree).size());
            }
            case "list" -> allPaths(tree).forEach((a, id) ->
                    System.out.printf("%-8s %s%n", a, tree.nodes().get(id).conclusion));
            case "answers" -> {
                List<Integer> list = new ArrayList<>();
                for (String a : answers.split(",")) list.add(Integer.parseInt(a.strip()));
                try {
                    System.out.print(render(walk(tree, list)));
                } catch (IllegalArgumentException e) {
                    System.out.println(e.getMessage());
                    System.exit(2);
                }
            }
            case "self-test" -> System.exit(selfTest(tree, locate("scenarios.txt")));
            default -> interactive(tree);
        }
    }
}
