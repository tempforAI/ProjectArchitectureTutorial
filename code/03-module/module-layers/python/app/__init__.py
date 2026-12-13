"""3.6 模块内部的分层（FastAPI 版）。

文件就是分层：
    schemas.py         web 层的 DTO 和格式校验（pydantic）
    web.py             路由、异常转状态码，不写业务规则
    application.py     应用服务：一个函数一个用例，开事务、编排
    domain.py          业务规则：Order 自己守住不变量，不认识 HTTP 也不认识 SQL
    infrastructure.py  仓储的 sqlite3 实现、建表、事务上下文
    anemic.py          同一个需求的贫血写法，用来对比
    pitfall.py         事务边界放错层的反例
"""
