"""出站适配器：「发短信」。这里只打印到控制台；接入真实短信平台时，换一个适配器即可。"""
from shop.domain import Order


class ConsoleSmsNotifier:
    def order_placed(self, order: Order) -> None:
        print(f"[sms] 给 {order.user_id} 发短信：订单 {order.id} 已创建，应付 {order.total} 元", flush=True)
