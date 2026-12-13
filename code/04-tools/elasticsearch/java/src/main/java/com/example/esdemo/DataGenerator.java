package com.example.esdemo;

import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * 造一批商品数据。
 * 用一个最简单的伪随机数生成器（线性同余），Python 版用完全相同的算法，所以两边生成的商品一模一样，结果可以直接对比。
 */
public final class DataGenerator {
    private DataGenerator() {
    }

    /** 一个品类：品牌和系列、标题模板、价格区间、标签 */
    record Category(String name, List<String[]> brands, List<String> titles, int lo, int hi, List<String> tags) {
    }

    static final List<Category> CATEGORIES = List.of(
            new Category("耳机",
                    List.of(new String[]{"Apple", "AirPods Pro"}, new String[]{"华为", "FreeBuds"},
                            new String[]{"小米", "Redmi Buds"}, new String[]{"索尼", "WF-1000XM"},
                            new String[]{"漫步者", "NeoBuds"}),
                    List.of("{brand} {series} 真无线蓝牙耳机 主动降噪", "{brand} {series} 蓝牙耳机 运动跑步 超长续航",
                            "{brand} {series} 降噪蓝牙耳机 入耳式"),
                    99, 1999, List.of("降噪", "蓝牙", "运动", "长续航")),
            new Category("键盘",
                    List.of(new String[]{"罗技", "G"}, new String[]{"雷蛇", "黑寡妇"}, new String[]{"樱桃", "MX"},
                            new String[]{"达尔优", "A"}, new String[]{"小米", "悦米"}),
                    List.of("{brand} {series} 机械键盘 87键 RGB背光 游戏", "{brand} {series} 无线机械键盘 办公 静音红轴",
                            "{brand} {series} 蓝牙键盘 三模 青轴"),
                    129, 1299, List.of("机械", "RGB", "无线", "办公")),
            new Category("手机",
                    List.of(new String[]{"Apple", "iPhone"}, new String[]{"华为", "Mate"}, new String[]{"小米", "Xiaomi"},
                            new String[]{"OPPO", "Find X"}, new String[]{"vivo", "X"}),
                    List.of("{brand} {series} 5G手机 256GB 拍照旗舰", "{brand} {series} 智能手机 512GB 长续航",
                            "{brand} {series} 5G 游戏手机 快充"),
                    1499, 9999, List.of("5G", "拍照", "快充", "旗舰")),
            new Category("鼠标",
                    List.of(new String[]{"罗技", "MX Master"}, new String[]{"雷蛇", "蝰蛇"}, new String[]{"小米", "便携"},
                            new String[]{"华为", "MateBook"}, new String[]{"微软", "Arc"}),
                    List.of("{brand} {series} 无线鼠标 静音 办公", "{brand} {series} 游戏鼠标 有线 RGB",
                            "{brand} {series} 蓝牙鼠标 轻薄便携"),
                    49, 899, List.of("无线", "静音", "游戏", "蓝牙")),
            new Category("充电器",
                    List.of(new String[]{"Anker", "安克"}, new String[]{"小米", "GaN"}, new String[]{"华为", "超级快充"},
                            new String[]{"Apple", "USB-C"}, new String[]{"倍思", "GaN"}),
                    List.of("{brand} {series} 65W 氮化镓充电器 多口快充", "{brand} {series} 20W 快充充电头",
                            "{brand} {series} 100W 充电器 笔记本可用"),
                    39, 399, List.of("快充", "氮化镓", "多口")));

    /** 线性同余伪随机数：state = state * A + C（long 溢出就相当于取低 64 位） */
    static final class Lcg {
        private long state;

        Lcg(long seed) {
            this.state = seed;
        }

        /** 返回 [0, n) 之间的整数 */
        int next(int n) {
            state = state * 6364136223846793005L + 1442695040888963407L;
            return (int) Long.remainderUnsigned(state >>> 33, n);
        }

        /** 返回 [lo, hi] 之间的整数 */
        int between(int lo, int hi) {
            return lo + next(hi - lo + 1);
        }
    }

    /** 生成 n 个商品：id → 商品 */
    public static Map<Long, Product> generate(int n) {
        Lcg rnd = new Lcg(42);
        Map<Long, Product> out = new LinkedHashMap<>();
        for (int i = 1; i <= n; i++) {
            Category c = CATEGORIES.get(i % CATEGORIES.size());
            String[] brand = c.brands().get(rnd.next(c.brands().size()));
            String template = c.titles().get(rnd.next(c.titles().size()));
            String title = template.replace("{brand}", brand[0])
                    .replace("{series}", brand[1] + " " + rnd.between(1, 9));
            double price = rnd.between(c.lo(), c.hi());
            int sales = rnd.between(0, 50000);
            // 从标签里不重复地挑两个
            int a = rnd.next(c.tags().size());
            int b = rnd.next(c.tags().size() - 1);
            if (b >= a) {
                b++;
            }
            List<String> tags = new ArrayList<>(List.of(c.tags().get(a), c.tags().get(b)));
            out.put((long) i, new Product(title, brand[0], c.name(), price, sales, tags));
        }
        return out;
    }
}
