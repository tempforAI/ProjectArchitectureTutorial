"""
反面教材：一个「什么都管」的下单服务（俗称上帝类）。

运行：python bad_version.py

看点：
 1. 低内聚：下单、算价、扣库存、拼 SQL、发短信、导出报表、重置密码……全挤在一个类里。
 2. 高耦合：方法内部直接 new 具体的短信客户端、直接改别人的「表」，
    想换一种通知方式、想单独测一下价格算得对不对，都做不到。
"""
from datetime import date


class SmsGateway:
    """「真实」的短信网关：每发一条都要花钱。这里用打印模拟。"""
    sent = 0

    def send(self, phone: str, text: str) -> None:
        SmsGateway.sent += 1
        print(f"    📱 [真实短信网关] 向 {phone} 发送：{text}（扣费 0.05 元）")


class SmtpMailer:
    def mail(self, to: str, subject: str) -> None:
        print(f"    📧 [真实邮件服务器] 发给 {to}：{subject}")


class OrderService:
    """上帝类。库存表、订单表、用户表都直接放在这里，任何方法都能随手改。"""

    def __init__(self) -> None:
        # 「数据库表」直接当成属性用（公共数据耦合：谁都能改）
        self.stock_table = {"SKU-APPLE": 10, "SKU-MILK": 2}
        self.price_table = {"SKU-APPLE": 500, "SKU-MILK": 1200}
        self.user_phone = {"u1": "138****0001"}
        self.user_password = {"u1": "123456"}
        self.order_table: list[str] = []
        self.sql_log: list[str] = []

    def place_order(self, user_id, level, items: dict, coupon, notify_type) -> str:
        """下单。一个方法做了 7 件事。notify_type 是「控制耦合」：调用方要知道我内部有几种通知方式。"""
        # 1. 校验
        if not items:
            return "ERROR:购物车是空的"
        # 2. 查库存（直接读表）
        for sku, qty in items.items():
            if self.stock_table.get(sku, 0) < qty:
                return f"ERROR:{sku} 库存不足"
        # 3. 算价格（会员折扣 + 优惠券，规则和其他代码搅在一起）
        total = sum(self.price_table[sku] * qty for sku, qty in items.items())
        if level == "GOLD":
            total = total * 90 // 100
        elif level == "SILVER":
            total = total * 95 // 100
        if coupon == "MINUS20" and total >= 10000:
            total -= 2000
        # 4. 扣库存（直接改表）
        for sku, qty in items.items():
            self.stock_table[sku] -= qty
        # 5. 存订单：手工拼 SQL（和具体数据库绑死）
        order_id = f"O{len(self.order_table) + 1}"
        self.sql_log.append(f"INSERT INTO t_order(id,user_id,total) VALUES('{order_id}','{user_id}',{total})")
        self.order_table.append(order_id)
        # 6. 发通知：直接 new 具体的类（换成微信通知？只能改这里）
        if notify_type == "sms":
            SmsGateway().send(self.user_phone[user_id], f"订单 {order_id} 已创建，金额 {total / 100} 元")
        elif notify_type == "email":
            SmtpMailer().mail(f"{user_id}@example.com", f"订单 {order_id} 已创建")
        # 7. 顺手打日志
        print(f"    [日志] {date.today()} 用户 {user_id} 下单 {order_id}")
        return f"{order_id}:{total}"

    def export_daily_report(self) -> str:
        """和下单毫无关系的功能也塞在这里（偶然内聚）"""
        return f"日报：今日订单 {len(self.order_table)} 笔"

    def reset_password(self, user_id: str, new_password: str) -> None:
        self.user_password[user_id] = new_password


if __name__ == "__main__":
    service = OrderService()

    print("场景 1：我只想测一下「金卡会员 9 折 + 满 100 减 20」算得对不对")
    print("  可价格计算藏在 place_order 中间，没法单独调用，只能真的下一单：")
    r = service.place_order("u1", "GOLD", {"SKU-APPLE": 4, "SKU-MILK": 1}, "MINUS20", "sms")
    print(f"  结果：{r}（3200 分 × 0.9 = 2880 分，不满 100 元，券不生效）")
    print(f"  副作用：库存被扣了（苹果剩 {service.stock_table['SKU-APPLE']}），"
          f"还真的发了 {SmsGateway.sent} 条短信，花了钱！")

    print()
    print("场景 2：产品经理说「通知改成微信」")
    print("  要改的地方：place_order 第 6 步的 if-else、调用方传的 notify_type 字符串、")
    print("  所有调用 place_order 的代码……而 place_order 里还有算价、扣库存，改错一行就出事故。")

    print()
    print("场景 3：别的同事想复用「会员折扣」的算法做一个「价格试算」页面")
    print("  做不到：折扣规则和扣库存、发短信写在同一个方法里，只能复制粘贴一份，")
    print("  以后折扣规则一改，两份代码就不一致了。")

    print()
    print("场景 4：一个类里放了互不相干的东西")
    print(f"  {service.export_daily_report()}；reset_password 也在这个类里。")
    print("  做报表的同事和做账号的同事，都要来改 OrderService，天天代码冲突。")
