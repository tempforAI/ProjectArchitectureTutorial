"""
2.2 分层架构：前台、后厨、仓库各管一摊

和 2.1 一样，它仍然是一个单体（一个进程）；区别在于代码内部按「层」分好了工：
  app/api           表现层（前台）：只管 HTTP
  app/services      业务层（后厨）：下单的规则都在这里
  app/repositories  数据访问层（仓库）：只管存取数据
  app/domain        各层共用的业务对象
main.py 是「组装车间」：把各层的对象 new 出来、连在一起（相当于 Spring 的依赖注入容器）。

运行：uvicorn app.main:app --port 8000
检查分层规则：lint-imports
"""
from fastapi import FastAPI

from app.api import on_business_error, router
from app.domain import BusinessError
from app.repositories import OrderRepository, ProductRepository, StockRepository, TransactionRunner
from app.services import AdminService, NotificationService, OrderService, ProductService

app = FastAPI(title="2.2 分层架构：电商下单")

products, stock, orders = ProductRepository(), StockRepository(), OrderRepository()
notification_service = NotificationService()
app.state.notification_service = notification_service
app.state.product_service = ProductService(products, stock)
app.state.order_service = OrderService(products, stock, orders, TransactionRunner(stock, orders),
                                       notification_service)
app.state.admin_service = AdminService(products, stock, orders, notification_service)

app.include_router(router)
app.add_exception_handler(BusinessError, on_business_error)
