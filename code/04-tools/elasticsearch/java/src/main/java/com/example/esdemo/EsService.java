package com.example.esdemo;

import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch._types.ElasticsearchException;
import co.elastic.clients.elasticsearch._types.SortOptions;
import co.elastic.clients.elasticsearch._types.SortOrder;
import co.elastic.clients.elasticsearch._types.aggregations.AggregationRange;
import co.elastic.clients.elasticsearch._types.aggregations.RangeBucket;
import co.elastic.clients.elasticsearch._types.aggregations.StringTermsBucket;
import co.elastic.clients.elasticsearch._types.query_dsl.Query;
import co.elastic.clients.elasticsearch.core.BulkRequest;
import co.elastic.clients.elasticsearch.core.SearchResponse;
import co.elastic.clients.elasticsearch.core.search.Hit;
import co.elastic.clients.elasticsearch.indices.analyze.AnalyzeToken;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Service;

import java.io.IOException;
import java.io.StringReader;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/** 和 ES 打交道的所有代码：建索引、批量写入、分词、搜索 */
@Service
public class EsService {

    /**
     * 索引的「表结构」：哪些字段要分词做全文搜索，哪些字段只做精确过滤、排序、聚合。
     * text：会被分词，进倒排索引。cjk 分词器把中文切成两两相连的「二元组」。
     * keyword：不分词，整个值当一个词，用来精确过滤、聚合、排序。
     */
    static final String INDEX_BODY = """
            {
              "settings": {"number_of_shards": 1, "number_of_replicas": 0},
              "mappings": {
                "properties": {
                  "title":    {"type": "text", "analyzer": "cjk"},
                  "brand":    {"type": "keyword"},
                  "category": {"type": "keyword"},
                  "tags":     {"type": "keyword"},
                  "price":    {"type": "double"},
                  "sales":    {"type": "integer"}
                }
              }
            }""";

    private final ElasticsearchClient es;
    private final String alias;

    public EsService(ElasticsearchClient es, @Value("${demo.alias}") String alias) {
        this.es = es;
        this.alias = alias;
    }

    public String alias() {
        return alias;
    }

    // ------------------------------------------------------------------
    // 索引管理
    // ------------------------------------------------------------------

    /** 别名当前指向的真实索引，没有就返回 null */
    public String currentIndex() throws IOException {
        try {
            return es.indices().getAlias(g -> g.name(alias)).result().keySet().stream().findFirst().orElse(null);
        } catch (ElasticsearchException e) {
            return null;    // 404：别名还不存在
        }
    }

    public void deleteAllVersions() throws IOException {
        for (String name : es.indices().get(g -> g.index(alias + "_v*").ignoreUnavailable(true)).result().keySet()) {
            es.indices().delete(d -> d.index(name));
        }
    }

    /** 建一个新索引，把传进来的商品批量写进去 */
    public int buildIndex(String name, Map<Long, Product> products) throws IOException {
        es.indices().create(c -> c.index(name).withJson(new StringReader(INDEX_BODY)));
        int count = 0;
        BulkRequest.Builder bulk = new BulkRequest.Builder();
        for (Map.Entry<Long, Product> e : products.entrySet()) {
            bulk.operations(op -> op.index(i -> i.index(name).id(e.getKey().toString()).document(e.getValue())));
            if (++count % 2000 == 0) {     // 每 2000 条发一批
                es.bulk(bulk.build());
                bulk = new BulkRequest.Builder();
            }
        }
        if (count % 2000 != 0) {
            es.bulk(bulk.build());
        }
        es.indices().refresh(r -> r.index(name));
        return count;
    }

    public void putAlias(String index) throws IOException {
        es.indices().putAlias(p -> p.index(index).name(alias));
    }

    /** 一个请求里「删旧加新」，原子地把别名切到新索引 */
    public void switchAlias(String oldIndex, String newIndex) throws IOException {
        es.indices().updateAliases(u -> {
            if (oldIndex != null) {
                u.actions(a -> a.remove(r -> r.index(oldIndex).alias(alias)));
            }
            return u.actions(a -> a.add(ad -> ad.index(newIndex).alias(alias)));
        });
        if (oldIndex != null) {
            es.indices().delete(d -> d.index(oldIndex));
        }
    }

    // ------------------------------------------------------------------
    // 写入和读取单个文档
    // ------------------------------------------------------------------

    public void index(long id, Product p) throws IOException {
        es.index(i -> i.index(alias).id(String.valueOf(id)).document(p));
    }

    /** 批量写入（发件箱同步用）。写 ES 是幂等的：同一个商品写多少次，结果都是最新值 */
    public void bulkIndex(Map<Long, Product> products) throws IOException {
        if (products.isEmpty()) {
            return;
        }
        BulkRequest.Builder bulk = new BulkRequest.Builder();
        products.forEach((id, p) -> bulk.operations(op -> op.index(i -> i.index(alias).id(id.toString()).document(p))));
        es.bulk(bulk.build());
    }

    public Product get(long id) throws IOException {
        return es.get(g -> g.index(alias).id(String.valueOf(id)), Product.class).source();
    }

    // ------------------------------------------------------------------
    // 分词
    // ------------------------------------------------------------------

    /** 同一段文字，两种分词器切出来的词。倒排索引里存的就是这些词 */
    public Map<String, List<String>> analyze(String text) throws IOException {
        Map<String, List<String>> out = new LinkedHashMap<>();
        for (String analyzer : List.of("standard", "cjk")) {
            out.put(analyzer, es.indices().analyze(a -> a.analyzer(analyzer).text(text)).tokens().stream()
                    .map(AnalyzeToken::token).toList());
        }
        return out;
    }

    // ------------------------------------------------------------------
    // 商品搜索
    // ------------------------------------------------------------------

    private static List<SortOptions> sorts(String sort) {
        SortOptions byScore = SortOptions.of(s -> s.score(sc -> sc.order(SortOrder.Desc)));
        SortOptions bySales = SortOptions.of(s -> s.field(f -> f.field("sales").order(SortOrder.Desc)));
        return switch (sort) {
            case "sales" -> List.of(bySales);
            case "price_asc" -> List.of(SortOptions.of(s -> s.field(f -> f.field("price").order(SortOrder.Asc))));
            case "price_desc" -> List.of(SortOptions.of(s -> s.field(f -> f.field("price").order(SortOrder.Desc))));
            default -> List.of(byScore, bySales);      // 相关度优先，一样的话销量高的在前
        };
    }

    public Map<String, Object> search(String q, String brand, Double minPrice, Double maxPrice, String sort,
                                      int page, int size) throws IOException {
        // must：参与打分的全文条件；filter：只过滤、不打分（还能被缓存，更快）
        Query query = Query.of(qb -> qb.bool(b -> {
            b.must(m -> m.match(mt -> mt.field("title").query(q).minimumShouldMatch("75%")));
            if (minPrice != null || maxPrice != null) {
                b.filter(f -> f.range(r -> r.number(n -> n.field("price").gte(minPrice).lte(maxPrice))));
            }
            return b;
        }));
        SearchResponse<Product> r = es.search(s -> {
            s.index(alias).query(query).sort(sorts(sort)).from((page - 1) * size).size(size)
                    .trackTotalHits(t -> t.enabled(true))
                    .highlight(h -> h.fields("title", f -> f).preTags("【").postTags("】"))
                    // 聚合：搜索结果里各品牌各有多少个，用来做页面左侧的「品牌筛选」
                    .aggregations("brands", a -> a.terms(t -> t.field("brand").size(10)))
                    .aggregations("price_ranges", a -> a.range(rg -> rg.field("price")
                            .ranges(AggregationRange.of(x -> x.to(200.0)),
                                    AggregationRange.of(x -> x.from(200.0).to(1000.0)),
                                    AggregationRange.of(x -> x.from(1000.0)))));
            if (brand != null) {
                // 品牌条件放在 post_filter：先聚合、后过滤，选了「华为」之后，左侧仍然能看到其他品牌各有多少个
                s.postFilter(pf -> pf.term(t -> t.field("brand").value(brand)));
            }
            return s;
        }, Product.class);

        List<Map<String, Object>> hits = new ArrayList<>();
        for (Hit<Product> h : r.hits().hits()) {
            Map<String, Object> m = new LinkedHashMap<>();
            m.put("id", Long.parseLong(h.id()));
            m.put("score", h.score() == null || h.score().isNaN() ? null : Math.round(h.score() * 100) / 100.0);
            List<String> hl = h.highlight().get("title");
            m.put("title", hl != null && !hl.isEmpty() ? hl.get(0) : h.source().title());
            m.put("brand", h.source().brand());
            m.put("price", h.source().price());
            m.put("sales", h.source().sales());
            hits.add(m);
        }
        Map<String, Long> brands = new LinkedHashMap<>();
        for (StringTermsBucket b : r.aggregations().get("brands").sterms().buckets().array()) {
            brands.put(b.key().stringValue(), b.docCount());
        }
        Map<String, Long> ranges = new LinkedHashMap<>();
        for (RangeBucket b : r.aggregations().get("price_ranges").range().buckets().array()) {
            ranges.put(b.key(), b.docCount());
        }
        Map<String, Object> out = new LinkedHashMap<>();
        out.put("q", q);
        out.put("total", r.hits().total().value());
        out.put("tookMs", r.took());
        out.put("hits", hits);
        out.put("brands", brands);
        out.put("priceRanges", ranges);
        return out;
    }
}
