"""
2.3 模块化单体（Python 版）。

仍然是一个进程、一个数据库，但按「业务」分成了几个模块（每个模块是一个子包）：
  shop.catalog       商品目录
  shop.inventory     库存
  shop.order         订单（调用 catalog、inventory 的公开接口，发布 OrderPlaced 事件）
  shop.notification  通知（订阅 OrderPlaced 事件，发短信）
  shop.admin         演示用的管理接口
  shop.shared        所有模块共用的基础设施：数据库连接与事务、进程内事件总线

约定（和 Spring Modulith 一样）：
  - 模块的 __init__.py 里导出的名字是「公开接口」；
  - 下划线开头的 _internal.py 是「内部实现」，别的模块不许 import；
  - 每个模块只读写自己前缀的表（catalog_*、inventory_*、orders_*、notification_*）。
这些约定由 import-linter 自动检查（见 .importlinter），不靠自觉。
"""
