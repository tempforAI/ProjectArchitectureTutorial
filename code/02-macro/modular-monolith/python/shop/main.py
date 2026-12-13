"""
程序入口：把各模块的路由装到同一个 FastAPI 应用里。
只有 main 可以碰各模块的 _internal（它负责「组装」），这条例外写在 .importlinter 里。
"""
from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse

from shop.admin import _internal as admin
from shop.catalog import _internal as catalog
from shop.inventory import _internal as inventory
from shop.notification import _internal as notification
from shop.order import _internal as order

app = FastAPI(title="2.3 模块化单体（Python 版）")
for m in (catalog, inventory, order, notification, admin):
    app.include_router(m.router)


@app.exception_handler(HTTPException)
async def http_error(_request, exc: HTTPException):
    return JSONResponse(status_code=exc.status_code, content={"error": exc.detail})
