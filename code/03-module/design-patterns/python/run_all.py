"""一次运行全部 8 个模式的演示：python run_all.py"""
import adapter
import chain
import decorator
import factory
import observer
import state_machine
import strategy
import template_method

DEMOS = [("策略：支付方式选择", strategy), ("工厂：创建支付客户端", factory), ("模板方法：报表导出", template_method),
         ("观察者：下单后通知", observer), ("责任链：下单校验", chain), ("状态机：订单状态流转", state_machine),
         ("装饰器：优惠叠加", decorator), ("适配器：接入第三方物流", adapter)]

if __name__ == "__main__":
    for title, module in DEMOS:
        print(f"\n===== {title} =====")
        module.main()
