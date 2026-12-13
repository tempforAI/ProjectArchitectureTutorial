package com.example.mongodemo;

import org.bson.Document;

import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.Map;

/**
 * 造数据：三个品类的商品，结构各不相同（这正是文档数据库擅长的）。
 * 用一个最简单的伪随机数生成器（线性同余），Python 版用完全相同的算法，所以两边生成的数据一模一样。
 */
public final class DataGenerator {
    private DataGenerator() {
    }

    /** 线性同余伪随机数：state = state * A + C（long 溢出就相当于取低 64 位） */
    static final class Lcg {
        private long state;

        Lcg(long seed) {
            this.state = seed;
        }

        /** 返回 [0, n) 之间的整数 */
        int next(int n) {
            state = state * 6364136223846793005L + 1442695040888963407L;
            return (int) ((state >>> 33) % n);
        }

        <T> T pick(List<T> items) {
            return items.get(next(items.size()));
        }
    }

    static final List<String> PHONE_BRANDS = List.of("华为", "小米", "Apple", "OPPO", "vivo");
    static final Map<String, String> OWN_CHIPS = Map.of("华为", "麒麟 9010", "Apple", "A18");  // 这两个品牌用自家芯片
    static final List<String> OTHER_CHIPS = List.of("骁龙 8 Gen 3", "天玑 9300");
    static final List<String> SHIRT_BRANDS = List.of("优衣库", "李宁", "安踏", "Nike");
    static final List<String> MATERIALS = List.of("纯棉", "速干", "莫代尔");
    static final List<String> PUBLISHERS = List.of("人民邮电出版社", "机械工业出版社", "电子工业出版社");
    static final List<String> AUTHORS = List.of("张三", "李四", "王五", "赵六");
    /** 评论内容跟着星级走 */
    static final Map<Integer, List<String>> REVIEW_TEXTS = Map.of(
            1, List.of("有点失望", "和描述不太一样"), 2, List.of("有点失望", "包装有点简陋"), 3, List.of("一般般", "还行吧"),
            4, List.of("物流很快", "和描述一致"), 5, List.of("很好用", "物超所值", "会回购"));

    private static Document attr(String k, Object v) {
        return new Document("k", k).append("v", v);
    }

    /** 第 i 个商品。不同品类的属性和 SKU 结构完全不同 */
    static Document makeProduct(int i, Lcg rnd) {
        int kind = i % 3;
        if (kind == 0) {   // 手机：SKU 按「颜色 × 存储」组合，属性是屏幕、芯片、电池
            String brand = rnd.pick(PHONE_BRANDS);
            int base = 1999 + rnd.next(60) * 100;
            List<Document> skus = new ArrayList<>();
            for (String c : List.of("黑色", "白色")) {
                for (String s : List.of("256GB", "512GB")) {
                    skus.add(new Document("skuId", "P" + i + "-" + c + "-" + s).append("color", c).append("storage", s)
                            .append("price", base + (s.equals("256GB") ? 0 : 1000)).append("stock", rnd.next(200)));
                }
            }
            String chip = OWN_CHIPS.containsKey(brand) ? OWN_CHIPS.get(brand) : rnd.pick(OTHER_CHIPS);
            String screen = String.format(Locale.ROOT, "%.1f英寸", 6 + rnd.next(8) / 10.0);
            String battery = (4500 + rnd.next(11) * 100) + "mAh";
            List<Document> attrs = List.of(attr("品牌", brand), attr("芯片", chip), attr("屏幕", screen),
                    attr("电池", battery));
            return new Document("_id", i).append("name", brand + " 手机 " + i).append("category", "手机")
                    .append("attrs", attrs).append("skus", skus);
        }
        if (kind == 1) {   // T 恤：SKU 按「颜色 × 尺码」组合，属性是材质、版型
            String brand = rnd.pick(SHIRT_BRANDS);
            int price = 59 + rnd.next(20) * 10;
            List<Document> skus = new ArrayList<>();
            for (String c : List.of("白色", "藏青")) {
                for (String z : List.of("M", "L", "XL")) {
                    skus.add(new Document("skuId", "T" + i + "-" + c + "-" + z).append("color", c).append("size", z)
                            .append("price", price).append("stock", rnd.next(100)));
                }
            }
            String material = rnd.pick(MATERIALS);
            String fit = rnd.pick(List.of("修身", "宽松", "常规"));
            return new Document("_id", i).append("name", brand + " T恤 " + i).append("category", "T恤")
                    .append("attrs", List.of(attr("品牌", brand), attr("材质", material), attr("版型", fit)))
                    .append("skus", skus);
        }
        // 图书：只有「平装 / 精装」两个 SKU，属性是作者、出版社、ISBN、页数
        int price = 39 + rnd.next(80);
        List<Document> skus = new ArrayList<>();
        skus.add(new Document("skuId", "B" + i + "-平装").append("binding", "平装").append("price", price)
                .append("stock", rnd.next(500)));
        skus.add(new Document("skuId", "B" + i + "-精装").append("binding", "精装").append("price", price + 30)
                .append("stock", rnd.next(100)));
        String author = rnd.pick(AUTHORS);
        String publisher = rnd.pick(PUBLISHERS);
        String pages = String.valueOf(200 + rnd.next(400));
        return new Document("_id", i).append("name", "架构入门 第" + i + "册").append("category", "图书")
                .append("attrs", List.of(attr("作者", author), attr("出版社", publisher),
                        attr("ISBN", "978-7-" + (100000 + i)), attr("页数", pages)))
                .append("skus", skus);
    }

    /** 生成结果：商品列表和评论列表。评论的 seq 是递增序号，之后换算成时间 */
    record Generated(List<Document> products, List<Document> reviews) {
    }

    static Generated generate(int nProducts, int reviewsPerProduct) {
        Lcg rnd = new Lcg(42);
        List<Document> products = new ArrayList<>();
        List<Document> reviews = new ArrayList<>();
        int seq = 0;
        for (int i = 1; i <= nProducts; i++) {
            products.add(makeProduct(i, rnd));
            int count = rnd.next(reviewsPerProduct * 2 + 1);     // 每个商品 0 到 2 倍平均数条评论
            for (int j = 0; j < count; j++) {
                seq++;
                String user = "用户" + rnd.next(5000);
                int stars = 1 + rnd.next(5);
                reviews.add(new Document("productId", i).append("user", user).append("stars", stars)
                        .append("text", rnd.pick(REVIEW_TEXTS.get(stars))).append("seq", seq));
            }
        }
        return new Generated(products, reviews);
    }
}
