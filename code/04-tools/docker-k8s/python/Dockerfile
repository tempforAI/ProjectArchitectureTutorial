# syntax=docker/dockerfile:1
# ============================================================
# 商品服务（Python 版）的多阶段构建
#
# 第一阶段在一个虚拟环境里装好依赖（有些包要编译，需要 gcc 之类的工具），
# 第二阶段只把装好的虚拟环境拷过去，编译工具不进最终镜像。
# ============================================================

# ---------- 第一阶段：安装依赖 ----------
FROM python:3.12-slim AS build
WORKDIR /build
RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

# 先只拷 requirements.txt：依赖没变就直接用缓存，改代码重新构建只要几秒
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# ---------- 第二阶段：运行 ----------
FROM python:3.12-slim
WORKDIR /app

# 不用 root 跑
RUN groupadd --system app && useradd --system --gid app --no-create-home app

COPY --from=build /opt/venv /opt/venv
COPY app ./app

ENV PATH="/opt/venv/bin:$PATH" \
    # 日志直接输出，不在缓冲区里攒着。容器日志靠的是标准输出，攒着就看不到了
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

USER app
EXPOSE 8090

# exec 形式启动，uvicorn 是 1 号进程，能收到 SIGTERM。
# --timeout-graceful-shutdown 20：收到 SIGTERM 后最多等 20 秒，把手上的请求处理完再退出。
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8090", "--timeout-graceful-shutdown", "20"]
