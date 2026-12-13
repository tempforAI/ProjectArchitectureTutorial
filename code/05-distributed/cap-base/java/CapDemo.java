import java.util.*;
import java.util.concurrent.atomic.AtomicLong;
import java.util.function.Supplier;

/**
 * CAP 演示：两个（或三个）副本 + 模拟网络分区，看「选 C」和「选 A」时系统的表现有什么不同。
 *
 * 运行（JDK 17+，不需要 Maven，也不需要 Docker）：
 *     java CapDemo.java
 *
 * 故事背景（和正文一致）：
 *   连锁餐厅有「北京店」「上海店」两家分店，共用一本「库存账本」（比如限量的招牌菜还剩几份）。
 *   两家店之间靠一根电话线同步账本。电话线断了，就是「网络分区」。
 */
public class CapDemo {

    /** CP 模式下，联系不上足够多的副本时，宁可报错也不返回可能错误的数据 */
    static class Unavailable extends RuntimeException {
        Unavailable(String msg) { super(msg); }
    }

    /** 带版本时间戳的值，用于「最后写入者胜出」（LWW）合并 */
    record Versioned(long value, long ts) {}

    /** 一个副本（一家分店手里的账本） */
    static class Replica {
        final String name;
        final Map<String, Versioned> value = new HashMap<>();
        // 每个 key 上做过的所有操作 {操作id: 增减量}：用于「按操作合并」。
        // 只增不减的操作集合，合并时取并集就行，这就是一种最简单的 CRDT 思路
        final Map<String, Map<String, Long>> ops = new HashMap<>();

        Replica(String name) { this.name = name; }

        long apply(String key, String opId, long delta, long ts) {
            Map<String, Long> keyOps = ops.computeIfAbsent(key, k -> new LinkedHashMap<>());
            if (keyOps.containsKey(opId)) {          // 同一个操作重复到达，不重复执行（幂等，5.3 节会细讲）
                return value.get(key).value();
            }
            keyOps.put(opId, delta);
            long newValue = value.getOrDefault(key, new Versioned(0, 0)).value() + delta;
            value.put(key, new Versioned(newValue, ts));
            return newValue;
        }
    }

    static class Cluster {
        final String mode;                                   // "CP" 或 "AP"
        final Map<String, Replica> replicas = new LinkedHashMap<>();
        final Set<Set<String>> cut = new HashSet<>();        // 断开的「电话线」
        final AtomicLong clock = new AtomicLong();           // 简化的全局时钟，用来给写入打时间戳
        final AtomicLong opSeq = new AtomicLong();

        Cluster(List<String> names, String mode) {
            this.mode = mode;
            names.forEach(n -> replicas.put(n, new Replica(n)));
        }

        // ---------------- 网络 ----------------
        void partition(List<String> sideA, List<String> sideB) {
            for (String a : sideA) for (String b : sideB) cut.add(Set.of(a, b));
            log("⚡ 网络分区！【" + String.join("、", sideA) + "】和【" + String.join("、", sideB) + "】之间的电话线断了");
        }

        /** 从 node 出发能联系上的副本（包括自己） */
        List<String> reachable(String node) {
            List<String> r = new ArrayList<>();
            for (String n : replicas.keySet()) {
                if (n.equals(node) || !cut.contains(Set.of(node, n))) r.add(n);
            }
            return r;
        }

        boolean hasMajority(String node) {
            return reachable(node).size() > replicas.size() / 2.0;
        }

        // ---------------- 读写 ----------------
        /** 在 node 这家店对 key 做一次增减（比如卖出一份：delta=-1） */
        long add(String node, String key, long delta) {
            if (mode.equals("CP") && !hasMajority(node)) {
                // 选 C：联系不上多数副本，没法保证大家看到的是同一个值，所以拒绝
                throw new Unavailable(node + "：联系不上多数副本，为了保证一致，拒绝这次写入");
            }
            String opId = "op" + opSeq.incrementAndGet() + "@" + node;
            long ts = clock.incrementAndGet();
            long result = 0;
            for (String n : reachable(node)) {               // 能联系上的副本都同步写一份
                long v = replicas.get(n).apply(key, opId, delta, ts);
                if (n.equals(node)) result = v;
            }
            return result;
        }

        long read(String node, String key) {
            if (mode.equals("CP") && !hasMajority(node)) {
                // 选 C：不确定自己手里是不是最新值，宁可不答
                throw new Unavailable(node + "：不确定自己的数据是不是最新的，拒绝读取");
            }
            if (mode.equals("CP")) {
                // 多数派读：问一圈能联系上的副本，取版本最新的那个
                return reachable(node).stream()
                        .map(n -> replicas.get(n).value.getOrDefault(key, new Versioned(0, 0)))
                        .max(Comparator.comparingLong(Versioned::ts)).orElseThrow().value();
            }
            // 选 A：直接返回自己手里的值，可能是旧的
            return replicas.get(node).value.getOrDefault(key, new Versioned(0, 0)).value();
        }

        // ---------------- 网络恢复后的合并 ----------------
        void heal(String strategy) {
            cut.clear();
            Collection<Replica> reps = replicas.values();
            Set<String> keys = new HashSet<>();
            reps.forEach(r -> keys.addAll(r.value.keySet()));
            for (String key : keys) {
                if (strategy.equals("lww")) {
                    // 最后写入者胜出：谁的时间戳大听谁的。简单，但会「丢掉」另一边的操作
                    Versioned winner = reps.stream()
                            .map(r -> r.value.getOrDefault(key, new Versioned(0, 0)))
                            .max(Comparator.comparingLong(Versioned::ts)).orElseThrow();
                    reps.forEach(r -> r.value.put(key, winner));
                } else {
                    // 按操作合并：把两边做过的操作取并集，重新算一遍。一个操作都不会丢
                    Map<String, Long> allOps = new LinkedHashMap<>();
                    reps.forEach(r -> allOps.putAll(r.ops.getOrDefault(key, Map.of())));
                    long ts = reps.stream().mapToLong(r -> r.value.getOrDefault(key, new Versioned(0, 0)).ts())
                            .max().orElse(0);
                    long sum = allOps.values().stream().mapToLong(Long::longValue).sum();
                    for (Replica r : reps) {
                        r.ops.put(key, new LinkedHashMap<>(allOps));
                        r.value.put(key, new Versioned(sum, ts));
                    }
                }
            }
            String name = strategy.equals("lww") ? "最后写入者胜出（LWW）" : "按操作合并（把两边的扣减都算上）";
            log("🔌 网络恢复，副本之间开始对账，合并方式：" + name);
        }
    }

    // ---------------------------------------------------------------------------
    // 演示用的小工具
    // ---------------------------------------------------------------------------
    static final String KEY = "招牌菜库存";

    static void log(String msg) { System.out.println("   " + msg); }

    static void tryDo(String desc, Supplier<Long> fn) {
        try {
            log("✅ " + desc + " → " + fn.get());
        } catch (Unavailable e) {
            log("❌ " + desc + " → 失败：" + e.getMessage());
        }
    }

    static void show(Cluster c, String key) {
        StringJoiner sj = new StringJoiner("，");
        c.replicas.forEach((n, r) -> sj.add(n + "=" + r.value.getOrDefault(key, new Versioned(0, 0)).value()));
        log("📒 各副本账本里的「" + key + "」：" + sj);
    }

    static void title(String s) {
        String bar = "=".repeat(64);
        System.out.println("\n" + bar + "\n" + s + "\n" + bar);
    }

    static void sceneNormal() {
        title("场景 1：网络正常，两家店的账本实时同步");
        Cluster c = new Cluster(List.of("北京店", "上海店"), "CP");
        c.add("北京店", KEY, 10);                       // 进货 10 份
        tryDo("北京店卖出 1 份", () -> c.add("北京店", KEY, -1));
        tryDo("上海店查询库存", () -> c.read("上海店", KEY));
        show(c, KEY);
        log("结论：没有分区时，C 和 A 可以兼得。");
    }

    static void sceneCp() {
        title("场景 2：选 C（一致性优先，CP），然后电话线断了");
        Cluster c = new Cluster(List.of("北京店", "上海店"), "CP");
        c.add("北京店", KEY, 10);
        c.partition(List.of("北京店"), List.of("上海店"));
        tryDo("上海店卖出 1 份", () -> c.add("上海店", KEY, -1));
        tryDo("北京店卖出 1 份", () -> c.add("北京店", KEY, -1));
        tryDo("上海店查询库存", () -> c.read("上海店", KEY));
        log("两个副本谁也联系不上「多数」（2 个里要 2 个），所以两边都暂停服务。");
        c.heal("lww");
        tryDo("恢复后，上海店卖出 1 份", () -> c.add("上海店", KEY, -1));
        show(c, KEY);
        log("结论：选 C，数据永远不会错，但分区期间用户会看到「系统繁忙，请稍后再试」。");
    }

    static void sceneAp(String strategy) {
        String label = strategy.equals("lww") ? "LWW" : "按操作合并";
        title("场景 3" + (strategy.equals("lww") ? "a" : "b") + "：选 A（可用性优先，AP），分区后合并方式 = " + label);
        Cluster c = new Cluster(List.of("北京店", "上海店"), "AP");
        c.add("北京店", KEY, 10);
        c.partition(List.of("北京店"), List.of("上海店"));
        tryDo("北京店卖出 1 份", () -> c.add("北京店", KEY, -1));
        tryDo("上海店卖出 1 份", () -> c.add("上海店", KEY, -1));
        tryDo("上海店查询库存（看不到北京卖掉的那份，是旧数据）", () -> c.read("上海店", KEY));
        show(c, KEY);
        c.heal(strategy);
        show(c, KEY);
        if (strategy.equals("lww")) {
            log("结论：两家店一共卖了 2 份，账本却只少了 1 份，一次扣减被「覆盖」掉了，可能超卖！");
        } else {
            log("结论：两边的扣减都算上，最终 = 8，正确。这就是「最终一致」：中间短暂不一致，最后对得上。");
        }
    }

    static void sceneOversell() {
        title("场景 4：选 A 的代价，库存只剩 1 份时两边同时卖出");
        Cluster c = new Cluster(List.of("北京店", "上海店"), "AP");
        c.add("北京店", KEY, 1);
        c.partition(List.of("北京店"), List.of("上海店"));
        tryDo("北京店卖出 1 份（自己看到还剩 1 份）", () -> c.add("北京店", KEY, -1));
        tryDo("上海店卖出 1 份（自己看到也还剩 1 份）", () -> c.add("上海店", KEY, -1));
        c.heal("ops");
        show(c, KEY);
        log("结论：合并后 = -1，超卖了 1 份。AP 系统要靠业务「补偿」：给其中一位顾客道歉、退款、送优惠券。");
        log("      所以「钱、库存最终扣减」这类数据通常选 CP，「浏览量、购物车、评论」这类数据可以选 AP。");
    }

    static void sceneQuorum() {
        title("场景 5：三个副本 + 多数派（ZooKeeper / etcd 的做法）");
        Cluster c = new Cluster(List.of("北京店", "上海店", "广州店"), "CP");
        c.add("北京店", KEY, 10);
        c.partition(List.of("北京店", "广州店"), List.of("上海店"));
        tryDo("北京店卖出 1 份（北京+广州 = 2 个，过半数）", () -> c.add("北京店", KEY, -1));
        tryDo("广州店查询库存", () -> c.read("广州店", KEY));
        tryDo("上海店卖出 1 份（只有自己 1 个，不过半数）", () -> c.add("上海店", KEY, -1));
        c.heal("lww");
        tryDo("恢复后，上海店查询库存", () -> c.read("上海店", KEY));
        log("结论：用奇数个副本，分区后「多数」那一边还能继续服务，只有少数派暂停。");
        log("      这就是 ZooKeeper、etcd 推荐部署 3 台或 5 台的原因。");
    }

    public static void main(String[] args) {
        // 统一用 UTF-8 输出，避免 Windows 或某些终端下中文变成问号
        System.setOut(new java.io.PrintStream(new java.io.FileOutputStream(java.io.FileDescriptor.out), true,
                java.nio.charset.StandardCharsets.UTF_8));
        sceneNormal();
        sceneCp();
        sceneAp("lww");
        sceneAp("ops");
        sceneOversell();
        sceneQuorum();
    }
}
