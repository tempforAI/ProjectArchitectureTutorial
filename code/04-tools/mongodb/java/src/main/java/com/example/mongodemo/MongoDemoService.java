package com.example.mongodemo;

import com.mongodb.MongoWriteException;
import com.mongodb.ErrorCategory;
import com.mongodb.client.ClientSession;
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.MongoDatabase;
import com.mongodb.client.model.CreateCollectionOptions;
import com.mongodb.client.model.IndexOptions;
import com.mongodb.client.model.Indexes;
import com.mongodb.client.model.ValidationOptions;
import com.mongodb.client.result.UpdateResult;
import org.bson.Document;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.web.server.ResponseStatusException;

import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.Date;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.TreeSet;

import static com.mongodb.client.model.Filters.eq;

/** 所有演示逻辑：建集合、查详情、按属性筛选、事务写评论、聚合、新品类 */
@Service
public class MongoDemoService {

    private static final Instant BASE_TIME = Instant.parse("2026-01-01T00:00:00Z");

    /** 校验规则：MongoDB 不强制表结构，但可以给集合加 JSON Schema 校验，至少保证关键字段存在、类型正确 */
    private static final Document PRODUCT_SCHEMA = Document.parse("""
            {"$jsonSchema": {
              "bsonType": "object",
              "required": ["name", "category", "skus"],
              "properties": {
                "name": {"bsonType": "string"},
                "category": {"bsonType": "string"},
                "skus": {"bsonType": "array", "minItems": 1,
                         "items": {"bsonType": "object", "required": ["skuId", "price"],
                                   "properties": {"price": {"bsonType": ["int", "long", "double", "decimal"], "minimum": 0}}}}
              }
            }}""");

    private final MongoClient client;
    private final MongoDatabase db;

    public MongoDemoService(MongoClient client, @Value("${demo.db}") String dbName) {
        this.client = client;
        this.db = client.getDatabase(dbName);
    }

    private MongoCollection<Document> products() {
        return db.getCollection("products");
    }

    private MongoCollection<Document> reviews() {
        return db.getCollection("reviews");
    }

    /** 商品文档里只冗余评论的摘要，完整评论在 reviews 集合里 */
    private static Document reviewSummary(Document r) {
        return new Document("user", r.get("user")).append("stars", r.get("stars")).append("text", r.get("text"))
                .append("createdAt", r.get("createdAt"));
    }

    // ------------------------------------------------------------------
    // 1. 建集合、建索引、造数据
    // ------------------------------------------------------------------
    public Map<String, Object> setup(int nProducts, int reviewsPerProduct) {
        products().drop();
        reviews().drop();
        db.createCollection("products", new CreateCollectionOptions()
                .validationOptions(new ValidationOptions().validator(PRODUCT_SCHEMA)));
        DataGenerator.Generated g = DataGenerator.generate(nProducts, reviewsPerProduct);
        for (Document r : g.reviews()) {
            int seq = (Integer) r.remove("seq");
            r.append("createdAt", Date.from(BASE_TIME.plus(seq, ChronoUnit.MINUTES)));
        }

        // 「计算模式」：评分的数量、总和提前算好存在商品里；「子集模式」：只把最新 3 条评论嵌进商品文档
        Map<Integer, List<Document>> byProduct = new LinkedHashMap<>();
        for (Document r : g.reviews()) {
            byProduct.computeIfAbsent(r.getInteger("productId"), k -> new ArrayList<>()).add(r);
        }
        for (Document p : g.products()) {
            List<Document> rs = byProduct.getOrDefault(p.getInteger("_id"), List.of());
            int sum = rs.stream().mapToInt(r -> r.getInteger("stars")).sum();
            p.append("rating", new Document("count", rs.size()).append("sum", sum).append("avg", 0));
            p.append("latestReviews", rs.stream()
                    .sorted(Comparator.comparing((Document r) -> r.getDate("createdAt")).reversed())
                    .limit(3).map(MongoDemoService::reviewSummary).toList());
        }
        products().insertMany(g.products());
        reviews().insertMany(g.reviews());
        // 平均分交给数据库算（和发表评论时的算法一样），保证 Java 版、Python 版结果一致
        products().updateMany(new Document("rating.count", new Document("$gt", 0)), List.of(Document.parse(
                "{$set: {'rating.avg': {$round: [{$divide: ['$rating.sum', '$rating.count']}, 2]}}}")));

        // 「属性模式」：所有属性统一存成 [{k, v}]，一个复合索引就能支持按任意属性筛选
        products().createIndex(Indexes.ascending("category", "attrs.k", "attrs.v"),
                new IndexOptions().name("category_attrs"));
        products().createIndex(Indexes.ascending("skus.price"), new IndexOptions().name("sku_price"));
        reviews().createIndex(Indexes.compoundIndex(Indexes.ascending("productId"), Indexes.descending("createdAt")),
                new IndexOptions().name("product_time"));

        Map<String, Object> r = new LinkedHashMap<>();
        r.put("products", products().countDocuments());
        r.put("reviews", reviews().countDocuments());
        Map<String, Object> idx = new LinkedHashMap<>();
        idx.put("products", indexNames(products()));
        idx.put("reviews", indexNames(reviews()));
        r.put("indexes", idx);
        return r;
    }

    private static List<String> indexNames(MongoCollection<Document> c) {
        TreeSet<String> names = new TreeSet<>();
        c.listIndexes().forEach(d -> names.add(d.getString("name")));
        return new ArrayList<>(names);
    }

    // ------------------------------------------------------------------
    // 2. 商品详情：一次查询
    // ------------------------------------------------------------------
    public Document getProduct(int id) {
        Document p = products().find(eq("_id", id)).first();
        if (p == null) {
            throw new ResponseStatusException(HttpStatus.NOT_FOUND, "商品不存在");
        }
        return p;
    }

    // ------------------------------------------------------------------
    // 3. 按任意属性筛选 + 看执行计划
    // ------------------------------------------------------------------

    /** 把执行计划树压平成 ["FETCH", "IXSCAN category_attrs"] 这样的列表，方便阅读 */
    private static List<String> planStages(Document plan) {
        List<String> out = new ArrayList<>();
        while (plan != null) {
            String stage = plan.getString("stage");
            out.add(plan.containsKey("indexName") ? stage + " " + plan.getString("indexName") : stage);
            plan = plan.get("inputStage", Document.class);
        }
        return out;
    }

    private Map<String, Object> explain(Document filter, Document hint) {
        Document cmd = new Document("find", "products").append("filter", filter);
        if (hint != null) {
            cmd.append("hint", hint);
        }
        Document e = db.runCommand(new Document("explain", cmd).append("verbosity", "executionStats"));
        Document stats = e.get("executionStats", Document.class);
        Map<String, Object> r = new LinkedHashMap<>();
        r.put("plan", planStages(e.get("queryPlanner", Document.class).get("winningPlan", Document.class)));
        r.put("docsExamined", stats.get("totalDocsExamined"));
        r.put("ms", stats.get("executionTimeMillis"));
        return r;
    }

    public Map<String, Object> search(String category, String attr, Integer maxPrice, int limit) {
        String[] kv = attr.split(":", 2);
        // $elemMatch：同一个数组元素要同时满足 k 和 v，否则「芯片=小米」这种错配也会被匹配上
        Document filter = new Document("category", category)
                .append("attrs", new Document("$elemMatch", new Document("k", kv[0]).append("v", kv[1])));
        if (maxPrice != null) {
            filter.append("skus.price", new Document("$lte", maxPrice));   // 只要有一个 SKU 的价格不超过 maxPrice
        }
        List<Map<String, Object>> sample = new ArrayList<>();
        for (Document d : products().find(filter).projection(new Document("name", 1).append("skus.price", 1))
                .sort(new Document("_id", 1)).limit(limit)) {
            Map<String, Object> m = new LinkedHashMap<>();
            m.put("id", d.get("_id"));
            m.put("name", d.get("name"));
            m.put("minPrice", d.getList("skus", Document.class).stream()
                    .mapToInt(s -> ((Number) s.get("price")).intValue()).min().orElse(0));
            sample.add(m);
        }
        Map<String, Object> r = new LinkedHashMap<>();
        r.put("filter", filter);
        r.put("count", products().countDocuments(filter));
        r.put("withIndex", explain(filter, null));
        r.put("withoutIndex", explain(filter, new Document("$natural", 1)));   // 强制不用索引：全集合扫描
        r.put("sample", sample);
        return r;
    }

    // ------------------------------------------------------------------
    // 4. 发表评论：多文档事务
    // ------------------------------------------------------------------
    /** 用「管道更新」一次算好：数量 +1、总分 + stars、最新评论放最前面只留 3 条，再重新算平均分 */
    private static List<Document> ratingPipeline(Document review) {
        return List.of(
                new Document("$set", new Document("rating.count", new Document("$add", List.of("$rating.count", 1)))
                        .append("rating.sum", new Document("$add", List.of("$rating.sum", review.getInteger("stars"))))
                        .append("latestReviews", new Document("$slice", List.of(
                                new Document("$concatArrays", List.of(List.of(reviewSummary(review)), "$latestReviews")),
                                3)))),
                Document.parse("{$set: {'rating.avg': {$round: [{$divide: ['$rating.sum', '$rating.count']}, 2]}}}"));
    }

    public Map<String, Object> addReview(int pid, Map<String, Object> body, boolean fail) {
        Document review = new Document("productId", pid).append("user", body.get("user"))
                .append("stars", ((Number) body.get("stars")).intValue()).append("text", body.get("text"))
                .append("createdAt", new Date());
        Map<String, Object> r = new LinkedHashMap<>();
        // 事务需要副本集（单节点也可以配成只有一个成员的副本集，docker-compose.yml 里就是这么做的）
        try (ClientSession session = client.startSession()) {
            session.withTransaction(() -> {
                reviews().insertOne(session, review);
                // 管道更新：数量 +1、总分 + stars、重算平均分、最新评论只留 3 条
                UpdateResult res = products().updateOne(session, eq("_id", pid), ratingPipeline(review));
                if (res.getMatchedCount() == 0) {
                    throw new ResponseStatusException(HttpStatus.NOT_FOUND, "商品不存在");
                }
                if (fail) {
                    throw new IllegalStateException("模拟：写完评论、更新完汇总后，程序出错了");
                }
                return null;
            });
            r.put("committed", true);
        } catch (IllegalStateException e) {
            r.put("committed", false);
            r.put("error", e.getMessage());
        }
        Document p = products().find(eq("_id", pid)).first();
        r.put("rating", p.get("rating"));
        if (Boolean.TRUE.equals(r.get("committed"))) {
            r.put("latestReviews", p.get("latestReviews"));
        }
        r.put("reviewsInDb", reviews().countDocuments(eq("productId", pid)));
        return r;
    }

    public Map<String, Object> listReviews(int pid, int page, int size) {
        List<Document> items = reviews().find(eq("productId", pid)).projection(new Document("_id", 0))
                .sort(new Document("createdAt", -1)).skip((page - 1) * size).limit(size).into(new ArrayList<>());
        Map<String, Object> r = new LinkedHashMap<>();
        r.put("productId", pid);
        r.put("total", reviews().countDocuments(eq("productId", pid)));
        r.put("page", page);
        r.put("items", items);
        return r;
    }

    // ------------------------------------------------------------------
    // 5. 聚合
    // ------------------------------------------------------------------
    public Map<String, Object> stars(int pid) {
        Map<String, Object> stars = new LinkedHashMap<>();
        reviews().aggregate(List.of(
                new Document("$match", new Document("productId", pid)),
                new Document("$group", new Document("_id", "$stars").append("count", new Document("$sum", 1))),
                new Document("$sort", new Document("_id", -1))
        )).forEach(d -> stars.put(d.get("_id") + "星", d.get("count")));
        Map<String, Object> r = new LinkedHashMap<>();
        r.put("productId", pid);
        r.put("stars", stars);
        return r;
    }

    public List<Document> categories() {
        return products().aggregate(List.of(
                new Document("$unwind", "$skus"),                    // 每个 SKU 展开成一行
                Document.parse("""
                        {$group: {_id: '$category', products: {$addToSet: '$_id'}, skus: {$sum: 1},
                                  minPrice: {$min: '$skus.price'}, maxPrice: {$max: '$skus.price'},
                                  stock: {$sum: '$skus.stock'}}}"""),
                Document.parse("""
                        {$project: {_id: 0, category: '$_id', products: {$size: '$products'}, skus: 1,
                                    minPrice: 1, maxPrice: 1, stock: 1}}"""),
                new Document("$sort", new Document("category", 1))
        )).into(new ArrayList<>());
    }

    // ------------------------------------------------------------------
    // 6. 新品类：不用改表结构
    // ------------------------------------------------------------------
    public Map<String, Object> createProduct(Document doc) {
        doc.putIfAbsent("rating", new Document("count", 0).append("sum", 0).append("avg", 0));
        doc.putIfAbsent("latestReviews", List.of());
        try {
            products().insertOne(doc);
        } catch (MongoWriteException e) {
            if (e.getError().getCategory() == ErrorCategory.DUPLICATE_KEY) {
                throw new ResponseStatusException(HttpStatus.CONFLICT, "商品 ID 已存在");
            }
            // 校验规则不通过
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST,
                    "文档校验失败（缺少必填字段或类型不对）：" + e.getError().getMessage());
        }
        Map<String, Object> r = new LinkedHashMap<>();
        r.put("inserted", doc.get("_id"));
        r.put("category", doc.get("category"));
        return r;
    }
}
