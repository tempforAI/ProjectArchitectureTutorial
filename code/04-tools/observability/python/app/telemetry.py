"""链路和日志的初始化。

和 Java 版对齐：
  - 链路：用 OpenTelemetry。设置了环境变量 OTEL_EXPORTER_OTLP_TRACES_ENDPOINT 才把 span 发给 Jaeger，
    不设置时 traceId 照样生成，只是不发送；
  - 日志：一行一个 JSON，字段名和 Java 版的 ECS 格式保持一致（@timestamp、log.level、message、traceId），
    这样在 ELK 或 Loki 里，两种语言的日志可以用同一套查询语句。
"""

import json
import logging
import os
import sys
from datetime import datetime, timezone

from opentelemetry import trace
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.sdk.trace.sampling import TraceIdRatioBased


def setup_tracing(service_name: str) -> None:
    # 采样率：和 Java 版的 management.tracing.sampling.probability 一个意思
    ratio = float(os.getenv("TRACING_SAMPLING", "1.0"))
    provider = TracerProvider(resource=Resource.create({"service.name": service_name}),
                              sampler=TraceIdRatioBased(ratio))
    if os.getenv("OTEL_EXPORTER_OTLP_TRACES_ENDPOINT"):
        # 延迟导入：不发送链路时连这个包都不用加载
        from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
        # 批量发送：攒一批再发，不会每个请求都多一次网络调用
        provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter()))
    trace.set_tracer_provider(provider)


def current_trace_id() -> str:
    ctx = trace.get_current_span().get_span_context()
    return format(ctx.trace_id, "032x") if ctx.is_valid else ""


class JsonFormatter(logging.Formatter):
    """把每条日志转成一行 JSON，并自动带上当前请求的 traceId / spanId。"""

    def __init__(self, service_name: str):
        super().__init__()
        self.service_name = service_name

    def format(self, record: logging.LogRecord) -> str:
        ctx = trace.get_current_span().get_span_context()
        doc = {
            "@timestamp": datetime.fromtimestamp(record.created, tz=timezone.utc).isoformat(),
            # WARNING 写成 WARN，和 Java 版一致，查询时不用写两种
            "log": {"level": "WARN" if record.levelname == "WARNING" else record.levelname, "logger": record.name},
            "service": {"name": self.service_name},
            "message": record.getMessage(),
        }
        if ctx.is_valid:
            doc["traceId"] = format(ctx.trace_id, "032x")
            doc["spanId"] = format(ctx.span_id, "016x")
        if record.exc_info:
            doc["error"] = {"stack_trace": self.formatException(record.exc_info)}
        return json.dumps(doc, ensure_ascii=False)


def setup_logging(service_name: str) -> None:
    handler = logging.StreamHandler(sys.stdout)   # 容器里日志一律打到标准输出，由平台统一收集
    handler.setFormatter(JsonFormatter(service_name))
    root = logging.getLogger()
    root.handlers = [handler]
    root.setLevel(logging.INFO)
    # uvicorn 自己的访问日志和指标里的信息重复，调成 WARNING 减少噪音
    logging.getLogger("uvicorn.access").setLevel(logging.WARNING)
