package com.example.esdemo;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.dao.DataAccessException;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Service;
import org.springframework.transaction.support.TransactionTemplate;
import org.springframework.web.server.ResponseStatusException;
import org.springframework.http.HttpStatus;

import java.io.IOException;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.TreeSet;

/** 主库 → ES 的数据同步：双写、发件箱、全量重建 */
@Service
public class SyncService {

    private static final Logger log = LoggerFactory.getLogger(SyncService.class);

    private final ProductRepository repo;
    private final EsService es;
    private final TransactionTemplate tx;

    public SyncService(ProductRepository repo, EsService es, TransactionTemplate tx) {
        this.repo = repo;
        this.es = es;
        this.tx = tx;
    }

    /** 建库造数据（主库 + ES），用「索引别名」指向真正的索引 */
    public Map<String, Object> setup(int n) throws IOException {
        long t0 = System.nanoTime();
        Map<Long, Product> products = DataGenerator.generate(n);
        repo.recreate(products);
        es.deleteAllVersions();
        String index = es.alias() + "_v1";
        int indexed = es.buildIndex(index, products);
        es.putAlias(index);
        Map<String, Object> r = new LinkedHashMap<>();
        r.put("products", n);
        r.put("indexed", indexed);
        r.put("index", index);
        r.put("alias", es.alias());
        r.put("seconds", Math.round((System.nanoTime() - t0) / 1e8) / 10.0);
        return r;
    }

    /** 改价格，三种同步方式 */
    public Map<String, Object> updatePrice(long id, double price, String mode) throws IOException {
        Map<String, Object> r = new LinkedHashMap<>();
        r.put("id", id);
        r.put("mode", mode);
        if (mode.equals("outbox")) {
            // 发件箱：改商品和写发件箱在同一个事务里，要么都成功要么都失败
            tx.executeWithoutResult(status -> {
                if (repo.updatePrice(id, price) == 0) {
                    throw new ResponseStatusException(HttpStatus.NOT_FOUND, "商品不存在");
                }
                repo.addOutbox(id);
            });
            r.put("db", "已提交（并记下一条待同步）");
            r.put("es", "由后台同步线程稍后写入");
            return r;
        }
        // 双写：先写主库，提交后再写 ES。两步之间没有事务保护
        if (repo.updatePrice(id, price) == 0) {
            throw new ResponseStatusException(HttpStatus.NOT_FOUND, "商品不存在");
        }
        if (mode.equals("dual_fail")) {
            // 模拟：主库已经提交，写 ES 时网络超时 / ES 挂了 / 进程重启
            r.put("db", "已提交");
            r.put("es", "写入失败（模拟），数据不一致了");
            return r;
        }
        es.index(id, repo.find(id).orElseThrow());
        r.put("db", "已提交");
        r.put("es", "已写入");
        return r;
    }

    /** 对比主库和 ES 里的数据是否一致 */
    public Map<String, Object> compareOne(long id) throws IOException {
        Product db = repo.find(id).orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "商品不存在"));
        Product doc = es.get(id);
        Map<String, Object> r = new LinkedHashMap<>();
        r.put("id", id);
        r.put("dbPrice", db.price());
        r.put("esPrice", doc.price());
        r.put("consistent", db.price() == doc.price());
        r.put("outboxPending", repo.outboxPending());
        return r;
    }

    /**
     * 后台同步：每 0.5 秒看一眼发件箱，把里面的商品「按主键重新读一遍最新数据」写进 ES，再删掉发件箱记录。
     * 用 Canal / Debezium 时，「发件箱」换成了数据库的 binlog，思路一样。
     */
    @Scheduled(fixedDelay = 500)
    public void syncOutbox() {
        try {
            List<long[]> rows = repo.outboxBatch(500);
            if (rows.isEmpty()) {
                return;
            }
            Map<Long, Product> latest = new LinkedHashMap<>();
            for (long pid : new TreeSet<>(rows.stream().map(r -> r[1]).toList())) {
                repo.find(pid).ifPresent(p -> latest.put(pid, p));
            }
            es.bulkIndex(latest);
            repo.deleteOutboxUpTo(rows.get(rows.size() - 1)[0]);
        } catch (DataAccessException e) {
            // 还没调用 /setup，表不存在
        } catch (Exception e) {
            // 写 ES 失败：发件箱记录不删，下一轮自动重试
            log.warn("同步失败，稍后重试：{}", e.getMessage());
        }
    }

    /**
     * 全量重建：从主库建一个新索引，建好后把别名原子地切过去。
     * 改了 mapping（比如换分词器）、或者发现数据不一致时用。切换前后搜索都不中断。
     */
    public Map<String, Object> reindex() throws IOException {
        long t0 = System.nanoTime();
        String old = es.currentIndex();
        int version = old == null ? 1 : Integer.parseInt(old.substring(old.lastIndexOf("_v") + 2)) + 1;
        String fresh = es.alias() + "_v" + version;
        Map<Long, Product> all = new LinkedHashMap<>();
        for (long id : repo.allIds()) {
            repo.find(id).ifPresent(p -> all.put(id, p));
        }
        int count = es.buildIndex(fresh, all);
        es.switchAlias(old, fresh);
        Map<String, Object> r = new LinkedHashMap<>();
        r.put("old", old);
        r.put("new", fresh);
        r.put("indexed", count);
        r.put("seconds", Math.round((System.nanoTime() - t0) / 1e8) / 10.0);
        return r;
    }
}
