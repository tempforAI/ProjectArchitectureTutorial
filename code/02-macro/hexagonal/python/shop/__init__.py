"""
2.4 六边形架构（端口与适配器）Python 版。

    shop.domain        领域：订单、商品、业务规则（满 300 减 30）。只用标准库
    shop.application   应用层：下单用例 + 端口（Protocol 接口）。只依赖 domain
    shop.adapters.*    适配器：web（FastAPI）、memory（内存）、sqlite（数据库）、sms（控制台短信）
    shop.main          组装根：读 STORAGE 环境变量，决定插哪个存储适配器

依赖方向：adapters → application → domain，永远从外往里。由 import-linter 检查（见 .importlinter）。
"""
