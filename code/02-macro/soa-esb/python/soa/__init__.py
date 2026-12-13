"""
2.5 SOA 与 ESB（Python 版）：三个独立运行的程序。

    soa.erp_service    库存系统（老 ERP）：只会说 XML，像一个老式 SOAP 服务。端口 8002
    soa.order_service  订单系统（新系统）：说 JSON。它不直接找 ERP，而是通过总线。端口 8001
    soa.bus            企业服务总线（ESB）：路由表 + 协议转换（JSON ⇄ XML）+ 统一日志 + 限流。端口 8000

调用关系：客户端 → 订单系统 → 总线 → ERP
"""
