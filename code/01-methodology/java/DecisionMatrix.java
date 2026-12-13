import java.io.FileDescriptor;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.PrintStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.*;

/**
 * 加权决策矩阵（Weighted Decision Matrix）
 *
 * 运行（JDK 17+，不需要编译、不需要 Maven）：
 *     java DecisionMatrix.java ../community-groupbuy.csv
 *
 * CSV 格式（第一行是表头）：
 *     质量属性,权重,方案A,方案B,...
 *
 * 它做三件事：
 * 1. 算出每个方案的加权总分并排名；
 * 2. 列出分数明细，看清楚分数从哪来；
 * 3. 敏感性分析：把每个属性的权重从 1 调到 5，看第一名会不会变。
 */
public class DecisionMatrix {

    /** 一个质量属性：名字、权重、各方案在它上面的得分 */
    static final class Criterion {
        final String name;
        int weight;
        final Map<String, Integer> scores;

        Criterion(String name, int weight, Map<String, Integer> scores) {
            this.name = name;
            this.weight = weight;
            this.scores = scores;
        }
    }

    record Result(String option, int score) {}

    static List<String> options = new ArrayList<>();
    static List<Criterion> criteria = new ArrayList<>();

    static void load(Path path) throws IOException {
        List<String> lines = Files.readAllLines(path, StandardCharsets.UTF_8);
        String[] header = lines.get(0).split(",");
        options = new ArrayList<>(Arrays.asList(header).subList(2, header.length));
        for (String line : lines.subList(1, lines.size())) {
            if (line.isBlank()) continue;
            String[] cols = line.split(",");
            Map<String, Integer> scores = new LinkedHashMap<>();
            for (int i = 0; i < options.size(); i++) {
                scores.put(options.get(i), Integer.parseInt(cols[i + 2].trim()));
            }
            criteria.add(new Criterion(cols[0].trim(), Integer.parseInt(cols[1].trim()), scores));
        }
    }

    /** 加权总分 = Σ(属性权重 × 方案在该属性上的得分) */
    static int total(String option) {
        return criteria.stream().mapToInt(c -> c.weight * c.scores.get(option)).sum();
    }

    static List<Result> ranking() {
        return options.stream()
                .map(o -> new Result(o, total(o)))
                .sorted(Comparator.comparingInt(Result::score).reversed())
                .toList();
    }

    public static void main(String[] args) throws IOException {
        // 保证在任何系统上中文都能正常输出
        System.setOut(new PrintStream(new FileOutputStream(FileDescriptor.out), true, StandardCharsets.UTF_8));
        load(Path.of(args.length > 0 ? args[0] : "../community-groupbuy.csv"));

        System.out.println("=== 1. 加权总分排名 ===");
        List<Result> rank = ranking();
        for (int i = 0; i < rank.size(); i++) {
            System.out.printf("%d. %-8s %4d 分%n", i + 1, rank.get(i).option(), rank.get(i).score());
        }

        System.out.println("\n=== 2. 分数明细（权重 × 得分）===");
        StringBuilder head = new StringBuilder(String.format("%-8s%4s  ", "属性", "权重"));
        options.forEach(o -> head.append(String.format("%8s  ", o)));
        System.out.println(head);
        for (Criterion c : criteria) {
            StringBuilder row = new StringBuilder(String.format("%-8s%4d  ", c.name, c.weight));
            options.forEach(o -> row.append(String.format("%8d  ", c.weight * c.scores.get(o))));
            System.out.println(row);
        }

        System.out.println("\n=== 3. 敏感性分析：单独调整某个属性的权重，第一名会变吗？===");
        String baselineWinner = rank.get(0).option();
        for (Criterion c : criteria) {
            int original = c.weight;
            List<String> flips = new ArrayList<>();
            for (int w = 1; w <= 5; w++) {
                c.weight = w;
                String winner = ranking().get(0).option();
                if (!winner.equals(baselineWinner)) {
                    flips.add("权重=" + w + " 时第一名变成「" + winner + "」");
                }
            }
            c.weight = original;
            System.out.println("- " + c.name + "：" + (flips.isEmpty() ? "无论权重 1~5，第一名都不变" : String.join("；", flips)));
        }

        System.out.println("\n提示：分数只是讨论的起点。如果前两名差距很小（比如 5% 以内），");
        System.out.println("请结合「将来的变化」和「改错的代价」做最终判断，并写进 ADR。");
    }
}
