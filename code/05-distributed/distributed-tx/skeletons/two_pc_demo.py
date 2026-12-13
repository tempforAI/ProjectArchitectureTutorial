"""
两阶段提交（2PC）骨架，单文件可运行：python two_pc_demo.py

对应正文：chapters/05-distributed/04-distributed-transactions.md 的 5.4.4 节

真实世界里 2PC 由数据库和事务管理器实现：MySQL 的 XA 事务（XA START / XA PREPARE / XA COMMIT），
Java 里的 JTA（Atomikos、Narayana），Seata 的 XA 模式。你一般不会自己写协调者。
这个骨架只是把协议过程和它的软肋演示出来：
1. 第一阶段（准备）：协调者问每个参与者「你能提交吗？」参与者把事情做完但不提交，锁住资源，投票
2. 第二阶段（提交 / 回滚）：全部投赞成票才提交，有一个反对就全部回滚
3. 软肋：参与者投了赞成票以后，只能等协调者的决定。协调者这时挂了，参与者就一直锁着资源，进退两难（同步阻塞）
"""
from __future__ import annotations


class Participant:
    def __init__(self, name: str, can_commit: bool = True):
        self.name, self.can_commit = name, can_commit
        self.state = "INIT"        # INIT → PREPARED → COMMITTED / ROLLED_BACK
        self.locked = False        # 准备阶段开始锁资源，第二阶段结束才释放

    def prepare(self, xid: str) -> bool:
        if not self.can_commit:
            print(f"   [{self.name}] 准备 {xid}：做不了（比如库存不足），投反对票")
            return False
        self.locked = True         # 相当于 XA PREPARE：改动写进日志、行锁不释放
        self.state = "PREPARED"
        print(f"   [{self.name}] 准备 {xid}：已经做完但没提交，锁住资源，投赞成票")
        return True

    def commit(self, xid: str) -> None:
        self.state, self.locked = "COMMITTED", False
        print(f"   [{self.name}] 提交 {xid}，释放锁")

    def rollback(self, xid: str) -> None:
        if self.state == "PREPARED":
            print(f"   [{self.name}] 回滚 {xid}，释放锁")
        else:
            print(f"   [{self.name}] 回滚 {xid}：没有准备过，什么也不用做")
        self.state, self.locked = "ROLLED_BACK", False


class Coordinator:
    def __init__(self, crash_after_prepare: bool = False):
        self.crash_after_prepare = crash_after_prepare

    def run(self, xid: str, participants: list[Participant]) -> None:
        print("   第一阶段：问所有参与者能不能提交")
        votes = []
        for p in participants:
            ok = p.prepare(xid)
            votes.append(ok)
            if not ok:
                break           # 有一个反对，后面的就不用问了
        if self.crash_after_prepare:
            print("   协调者在发出决定之前宕机了！")
            return
        if all(votes) and len(votes) == len(participants):
            print("   第二阶段：全部赞成 → 提交")
            for p in participants:
                p.commit(xid)
        else:
            print("   第二阶段：有人反对 → 全部回滚")
            for p in participants:
                p.rollback(xid)


def title(t: str) -> None:
    print("\n" + "=" * 60 + f"\n{t}\n" + "=" * 60)


if __name__ == "__main__":
    import sys
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    title("1) 正常：订单库、库存库都能提交")
    Coordinator().run("xa-1", [Participant("订单库"), Participant("库存库")])

    title("2) 库存库投反对票：全部回滚")
    Coordinator().run("xa-2", [Participant("订单库"), Participant("库存库", can_commit=False)])

    title("3) 协调者在第一阶段之后宕机：参与者卡住")
    ps = [Participant("订单库"), Participant("库存库")]
    Coordinator(crash_after_prepare=True).run("xa-3", ps)
    for p in ps:
        print(f"   [{p.name}] 状态 {p.state}，锁{'还没释放' if p.locked else '已释放'}："
              f"不知道该提交还是回滚，只能等协调者恢复")
    print("   ← 这就是 2PC 的同步阻塞：被锁住的行，其他事务都得排队等")
