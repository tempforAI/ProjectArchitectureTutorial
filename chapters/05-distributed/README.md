# 第 5 章　分布式系统的核心问题

> 本章的每一节都有：正文（这一页链接过去）、Java + Python 两份可运行代码、一个 3 到 5 分钟的配音动画视频。

## 本章导读：餐厅开成了连锁店之后

前几章里，我们的餐厅从一家小面馆，长成了分工明确的大餐厅（第 2、3 章），又学会了用 Redis、Kafka 这些「专业设备」（第 4 章）。

当餐厅变成**连锁店**，同一件事就要在好几家店、好几个后厨、好几本账本之间协作完成。一张订单要经过下单、扣库存、扣余额、发积分，每一步可能在不同的服务、不同的数据库、甚至不同的机房里。这时候会冒出一批「单机时代从来不用操心」的问题：

| 单机时代 | 分布式之后 | 本章对应小节 |
| --- | --- | --- |
| 数据只有一份，读到的一定是最新的 | 数据有好几份，网络一断，各份对不上 | 5.1 CAP 与 BASE |
| 数据库就是唯一的真相 | 缓存和数据库是两份数据，并发更新会留下脏数据 | 5.2 缓存一致性 |
| 一个请求就执行一次 | 超时重试、用户连点、消息重投，同一个请求会来好几次 | 5.3 幂等 |
| 一个数据库事务就能「要么全成，要么全不成」 | 一个流程跨了好几个服务、好几个数据库，事务管不到 | 5.4 分布式事务 |
| 一个程序崩了就崩了 | 一个下游变慢，会把整条调用链拖垮（雪崩） | 5.5 限流、熔断、降级 |
| 自增主键、`synchronized` 就够了 | 多台机器怎么生成不重复的 ID？多台机器之间怎么加锁？ | 5.6 分布式 ID 与分布式锁 |

这些问题**没有完美答案**，每一种方案都是在「一致性、可用性、性能、复杂度」之间做取舍。所以本章每一节都会讲清楚四件事：

1. **问题到底是怎么发生的**：用时序图把出错的那一刻画出来；
2. **有哪几种方案**：从最简单的到最重的；
3. **各自的代价**：一张对比表；
4. **什么时候选哪个**：信号清单 + 决策树。

## 小节列表

| 小节 | 一句话 | 正文 | 代码 | 视频 |
| --- | --- | --- | --- | --- |
| 5.1 CAP 与 BASE：为什么不能什么都要 | 网络断了，只能在「数据一致」和「照常服务」之间二选一 | [01-cap-base.md](./01-cap-base.md) | [cap-base](../../code/05-distributed/cap-base/) | [ch05-01-cap-base.mp4](../../videos/ch05-01-cap-base.mp4) |
| 5.2 缓存一致性：先删缓存还是先改数据库 | 几种更新顺序哪些会留下脏数据，延迟双删和订阅 binlog 怎么补救 | [02-cache-consistency.md](./02-cache-consistency.md) | [cache-consistency](../../code/05-distributed/cache-consistency/) | [ch05-02-cache-consistency.mp4](../../videos/ch05-02-cache-consistency.mp4) |
| 5.3 幂等：同一个请求来两次怎么办 | 幂等键 + 唯一索引、Token、状态机、消息去重 | [03-idempotency.md](./03-idempotency.md) | [idempotency](../../code/05-distributed/idempotency/) | [ch05-03-idempotency.mp4](../../videos/ch05-03-idempotency.mp4) |
| 5.4 分布式事务：2PC、TCC、Saga、本地消息表怎么选 | 跨服务的「要么都成功，要么都撤销」 | [04-distributed-transactions.md](./04-distributed-transactions.md) | [distributed-tx](../../code/05-distributed/distributed-tx/) | [ch05-04-distributed-transactions.mp4](../../videos/ch05-04-distributed-transactions.mp4) |
| 5.5 限流、熔断、降级：系统的「保险丝」 | 令牌桶、滑动窗口、熔断器三种状态、兜底数据 | [05-rate-limit-circuit-breaker.md](./05-rate-limit-circuit-breaker.md) | [resilience](../../code/05-distributed/resilience/) | [ch05-05-rate-limit-circuit-breaker.mp4](../../videos/ch05-05-rate-limit-circuit-breaker.mp4) |
| 5.6 分布式 ID 与分布式锁 | 雪花算法、号段模式；Redis 锁、Redisson、ZooKeeper 锁 | [06-distributed-id-lock.md](./06-distributed-id-lock.md) | [id-lock](../../code/05-distributed/id-lock/) | [ch05-06-distributed-id-lock.mp4](../../videos/ch05-06-distributed-id-lock.mp4) |

## 本章怎么读

- **先读 5.1。** CAP 和 BASE 是后面所有小节的「世界观」：后面讲的缓存一致性、幂等、分布式事务，本质上都是「选了 A（可用性）之后，怎么让数据最终对得上」。
- **5.2 之前先复习 4.1 Redis。** 4.1 讲了缓存的基本用法和穿透、击穿、雪崩；5.2 不再重复这些，专门讲「缓存和数据库怎么保持一致」。
- **5.3 幂等是 5.4 的地基。** 本地消息表、Saga、TCC 都依赖「重试」，而重试的前提是每一步都可以安全地重复执行。建议按顺序读。
- **5.5 和 5.6 相对独立**，可以按需要先读。5.6 的分布式锁会和 4.1 里的简单 Redis 锁对比，讲清楚它在哪些情况下不够用。
- 每一节的代码都能**一条命令跑起来**，并且故意把「出错的那一刻」做成了可以复现的演示。**一定要亲手跑一遍**，看着脏数据出现，比读十遍文字都管用。

## 本章用到的工具一览

| 问题 | 本章点名的工具 |
| --- | --- |
| 一致性与协调 | ZooKeeper、etcd、Consul（偏 CP）；Eureka、Nacos 临时实例、Cassandra（偏 AP） |
| 缓存一致性 | Redis、Canal、Debezium（订阅 MySQL binlog）、Kafka / RocketMQ（删除重试） |
| 幂等 | Redis（`SET NX`、Token）、数据库唯一索引、状态机条件更新 |
| 分布式事务 | Seata（AT / TCC / Saga / XA 模式）、RocketMQ 事务消息、本地消息表 + Kafka |
| 限流熔断降级 | Sentinel、Resilience4j、Hystrix（已停止维护）、Envoy、Nginx、Spring Cloud Gateway |
| 分布式 ID 与锁 | 雪花算法、美团 Leaf、百度 UidGenerator；Redisson、ZooKeeper + Curator、etcd |

## 学完本章，你应该能做到

- [ ] 拿到一个业务，能**按数据分类**说清楚哪些要强一致、哪些可以最终一致
- [ ] 写缓存更新代码时，知道**为什么**是先改库再删缓存，以及什么时候要上延迟双删或 binlog
- [ ] 给任何一个「写」接口设计**幂等**方案
- [ ] 遇到跨服务的流程，能在本地消息表、Saga、TCC、2PC 之间**做出选择并说出理由**
- [ ] 给一个对外接口配上**限流、熔断和降级**，并说清楚阈值怎么定
- [ ] 知道雪花算法的**时钟回拨**问题，知道 Redis 锁在什么情况下**会失效**

---

**上一章**：[第 4 章 常用中间件与工具](../04-tools/README.md) ｜ **下一章**：[第 6 章 贯穿实战：一个电商下单系统的十年演进](../06-evolution/README.md)
