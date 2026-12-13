"""
CAP 演示：两个（或三个）副本 + 模拟网络分区，看「选 C」和「选 A」时系统的表现有什么不同。

运行：python cap_demo.py
不依赖任何第三方库，也不需要 Docker。

故事背景（和正文一致）：
  连锁餐厅有「北京店」「上海店」两家分店，共用一本「库存账本」（比如限量的招牌菜还剩几份）。
  两家店之间靠一根电话线同步账本。电话线断了，就是「网络分区」。
"""
from __future__ import annotations

import itertools


class Unavailable(Exception):
    """CP 模式下，联系不上足够多的副本时，宁可报错也不返回可能错误的数据"""


class Replica:
    """一个副本（一家分店手里的账本）"""

    def __init__(self, name: str):
        self.name = name
        # 每个 key 当前的值和版本时间戳：用于「最后写入者胜出」（LWW）合并
        self.value: dict[str, tuple[int, int]] = {}
        # 每个 key 上做过的所有操作 {操作id: 增减量}：用于「按操作合并」
        # 只增不减的操作集合，合并时取并集就行，这就是一种最简单的 CRDT 思路
        self.ops: dict[str, dict[str, int]] = {}

    def apply(self, key: str, op_id: str, delta: int, ts: int) -> int:
        ops = self.ops.setdefault(key, {})
        if op_id in ops:            # 同一个操作重复到达，不重复执行（幂等，5.3 节会细讲）
            return self.value[key][0]
        ops[op_id] = delta
        new_value = self.value.get(key, (0, 0))[0] + delta
        self.value[key] = (new_value, ts)
        return new_value


class Cluster:
    def __init__(self, names: list[str], mode: str):
        assert mode in ("CP", "AP")
        self.mode = mode
        self.replicas = {n: Replica(n) for n in names}
        self.cut: set[frozenset] = set()          # 断开的「电话线」
        self.clock = itertools.count(1)            # 简化的全局时钟，用来给写入打时间戳
        self.op_seq = itertools.count(1)

    # ---------------- 网络 ----------------
    def partition(self, side_a: list[str], side_b: list[str]) -> None:
        for a in side_a:
            for b in side_b:
                self.cut.add(frozenset((a, b)))
        log(f"⚡ 网络分区！【{'、'.join(side_a)}】和【{'、'.join(side_b)}】之间的电话线断了")

    def reachable(self, node: str) -> list[str]:
        """从 node 出发能联系上的副本（包括自己）"""
        return [n for n in self.replicas if n == node or frozenset((node, n)) not in self.cut]

    def has_majority(self, node: str) -> bool:
        return len(self.reachable(node)) > len(self.replicas) / 2

    # ---------------- 读写 ----------------
    def add(self, node: str, key: str, delta: int) -> int:
        """在 node 这家店对 key 做一次增减（比如卖出一份：delta=-1）"""
        if self.mode == "CP" and not self.has_majority(node):
            # 选 C：联系不上多数副本，没法保证大家看到的是同一个值，所以拒绝
            raise Unavailable(f"{node}：联系不上多数副本，为了保证一致，拒绝这次写入")
        op_id = f"op{next(self.op_seq)}@{node}"
        ts = next(self.clock)
        result = None
        for n in self.reachable(node):          # 能联系上的副本都同步写一份
            v = self.replicas[n].apply(key, op_id, delta, ts)
            if n == node:
                result = v
        return result

    def read(self, node: str, key: str) -> int:
        if self.mode == "CP" and not self.has_majority(node):
            # 选 C：不确定自己手里是不是最新值，宁可不答
            raise Unavailable(f"{node}：不确定自己的数据是不是最新的，拒绝读取")
        if self.mode == "CP":
            # 多数派读：问一圈能联系上的副本，取版本最新的那个
            best = max((self.replicas[n].value.get(key, (0, 0)) for n in self.reachable(node)),
                       key=lambda vt: vt[1])
            return best[0]
        # 选 A：直接返回自己手里的值，可能是旧的
        return self.replicas[node].value.get(key, (0, 0))[0]

    # ---------------- 网络恢复后的合并 ----------------
    def heal(self, strategy: str = "lww") -> None:
        self.cut.clear()
        reps = list(self.replicas.values())
        for key in {k for r in reps for k in r.value}:
            if strategy == "lww":
                # 最后写入者胜出：谁的时间戳大听谁的。简单，但会「丢掉」另一边的操作
                winner = max((r.value.get(key, (0, 0)) for r in reps), key=lambda vt: vt[1])
                for r in reps:
                    r.value[key] = winner
            else:
                # 按操作合并：把两边做过的操作取并集，重新算一遍。一个操作都不会丢
                all_ops: dict[str, int] = {}
                for r in reps:
                    all_ops.update(r.ops.get(key, {}))
                ts = max(r.value.get(key, (0, 0))[1] for r in reps)
                for r in reps:
                    r.ops[key] = dict(all_ops)
                    r.value[key] = (sum(all_ops.values()), ts)
        name = "最后写入者胜出（LWW）" if strategy == "lww" else "按操作合并（把两边的扣减都算上）"
        log(f"🔌 网络恢复，副本之间开始对账，合并方式：{name}")


# ---------------------------------------------------------------------------
# 演示用的小工具
# ---------------------------------------------------------------------------

def log(msg: str) -> None:
    print("   " + msg)


def try_do(desc: str, fn):
    try:
        r = fn()
        log(f"✅ {desc} → {r}")
        return r
    except Unavailable as e:
        log(f"❌ {desc} → 失败：{e}")
        return None


def show(cluster: Cluster, key: str) -> None:
    parts = [f"{n}={r.value.get(key, (0, 0))[0]}" for n, r in cluster.replicas.items()]
    log("📒 各副本账本里的「" + key + "」：" + "，".join(parts))


def title(s: str) -> None:
    print("\n" + "=" * 64 + f"\n{s}\n" + "=" * 64)


KEY = "招牌菜库存"


def scene_normal():
    title("场景 1：网络正常，两家店的账本实时同步")
    c = Cluster(["北京店", "上海店"], "CP")
    c.add("北京店", KEY, 10)                       # 进货 10 份
    try_do("北京店卖出 1 份", lambda: c.add("北京店", KEY, -1))
    try_do("上海店查询库存", lambda: c.read("上海店", KEY))
    show(c, KEY)
    log("结论：没有分区时，C 和 A 可以兼得。")


def scene_cp():
    title("场景 2：选 C（一致性优先，CP），然后电话线断了")
    c = Cluster(["北京店", "上海店"], "CP")
    c.add("北京店", KEY, 10)
    c.partition(["北京店"], ["上海店"])
    try_do("上海店卖出 1 份", lambda: c.add("上海店", KEY, -1))
    try_do("北京店卖出 1 份", lambda: c.add("北京店", KEY, -1))
    try_do("上海店查询库存", lambda: c.read("上海店", KEY))
    log("两个副本谁也联系不上「多数」（2 个里要 2 个），所以两边都暂停服务。")
    c.heal()
    try_do("恢复后，上海店卖出 1 份", lambda: c.add("上海店", KEY, -1))
    show(c, KEY)
    log("结论：选 C，数据永远不会错，但分区期间用户会看到「系统繁忙，请稍后再试」。")


def scene_ap(strategy: str):
    label = "LWW" if strategy == "lww" else "按操作合并"
    title(f"场景 3{'a' if strategy == 'lww' else 'b'}：选 A（可用性优先，AP），分区后合并方式 = {label}")
    c = Cluster(["北京店", "上海店"], "AP")
    c.add("北京店", KEY, 10)
    c.partition(["北京店"], ["上海店"])
    try_do("北京店卖出 1 份", lambda: c.add("北京店", KEY, -1))
    try_do("上海店卖出 1 份", lambda: c.add("上海店", KEY, -1))
    try_do("上海店查询库存（看不到北京卖掉的那份，是旧数据）", lambda: c.read("上海店", KEY))
    show(c, KEY)
    c.heal(strategy)
    show(c, KEY)
    if strategy == "lww":
        log("结论：两家店一共卖了 2 份，账本却只少了 1 份，一次扣减被「覆盖」掉了，可能超卖！")
    else:
        log("结论：两边的扣减都算上，最终 = 8，正确。这就是「最终一致」：中间短暂不一致，最后对得上。")


def scene_oversell():
    title("场景 4：选 A 的代价，库存只剩 1 份时两边同时卖出")
    c = Cluster(["北京店", "上海店"], "AP")
    c.add("北京店", KEY, 1)
    c.partition(["北京店"], ["上海店"])
    try_do("北京店卖出 1 份（自己看到还剩 1 份）", lambda: c.add("北京店", KEY, -1))
    try_do("上海店卖出 1 份（自己看到也还剩 1 份）", lambda: c.add("上海店", KEY, -1))
    c.heal("ops")
    show(c, KEY)
    log("结论：合并后 = -1，超卖了 1 份。AP 系统要靠业务「补偿」：给其中一位顾客道歉、退款、送优惠券。")
    log("      所以「钱、库存最终扣减」这类数据通常选 CP，「浏览量、购物车、评论」这类数据可以选 AP。")


def scene_quorum():
    title("场景 5：三个副本 + 多数派（ZooKeeper / etcd 的做法）")
    c = Cluster(["北京店", "上海店", "广州店"], "CP")
    c.add("北京店", KEY, 10)
    c.partition(["北京店", "广州店"], ["上海店"])
    try_do("北京店卖出 1 份（北京+广州 = 2 个，过半数）", lambda: c.add("北京店", KEY, -1))
    try_do("广州店查询库存", lambda: c.read("广州店", KEY))
    try_do("上海店卖出 1 份（只有自己 1 个，不过半数）", lambda: c.add("上海店", KEY, -1))
    c.heal()
    try_do("恢复后，上海店查询库存", lambda: c.read("上海店", KEY))
    log("结论：用奇数个副本，分区后「多数」那一边还能继续服务，只有少数派暂停。")
    log("      这就是 ZooKeeper、etcd 推荐部署 3 台或 5 台的原因。")


if __name__ == "__main__":
    import sys
    sys.stdout.reconfigure(encoding="utf-8")   # 避免 Windows 终端下中文乱码
    scene_normal()
    scene_cp()
    scene_ap("lww")
    scene_ap("ops")
    scene_oversell()
    scene_quorum()
