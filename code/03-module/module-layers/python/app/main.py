"""组装应用。uvicorn app.main:app 启动时用环境变量 DB_PATH 指定库文件。"""
from __future__ import annotations

import os
import tempfile

from fastapi import FastAPI

from .infrastructure import init_db
from .web import install_error_handlers, router


def create_app(db_path: str) -> FastAPI:
    init_db(db_path)  # 每次启动重建表和初始数据，演示用
    app = FastAPI(title="3.6 模块内部的分层")
    app.state.db_path = db_path
    app.include_router(router)
    install_error_handlers(app)
    return app


app = create_app(os.environ.get("DB_PATH", os.path.join(tempfile.gettempdir(), "ch3-layers.db")))
