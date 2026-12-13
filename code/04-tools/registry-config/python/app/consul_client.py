"""
直接用 HTTP 调 Consul 的 API，不依赖第三方 Consul 客户端库。

这样写是为了让你看清：所谓「注册」「发现」「读配置」，底层就是几个普通的 HTTP 请求。
Java 版里 Spring Cloud Consul 帮你做的，也正是这几件事。

    注册：PUT  /v1/agent/service/register
    注销：PUT  /v1/agent/service/deregister/<实例id>
    发现：GET  /v1/health/service/<服务名>?passing=true      （只要健康的实例）
    配置：GET  /v1/kv/<key>?index=<上次的版本号>&wait=30s   （阻塞查询：没变化就挂着等，变了立刻返回）
"""
from __future__ import annotations

import base64

import httpx


class Consul:
    def __init__(self, base_url: str):
        # 阻塞查询最多挂 30 秒，所以读超时要比它长
        self.http = httpx.AsyncClient(base_url=base_url, timeout=httpx.Timeout(40.0, connect=2.0))

    async def register(self, service: str, instance_id: str, host: str, port: int, health_path: str,
                       meta: dict) -> None:
        body = {
            "ID": instance_id,
            "Name": service,
            "Address": host,
            "Port": port,
            "Meta": meta,
            "Check": {                                      # 让 Consul 定期来「体检」
                "HTTP": f"http://{host}:{port}{health_path}",
                "Interval": "5s",                           # 每 5 秒一次
                "Timeout": "2s",
                "DeregisterCriticalServiceAfter": "30s",    # 连续不健康 30 秒就注销
            },
        }
        (await self.http.put("/v1/agent/service/register", json=body)).raise_for_status()

    async def deregister(self, instance_id: str) -> None:
        await self.http.put(f"/v1/agent/service/deregister/{instance_id}")

    async def healthy_instances(self, service: str) -> list[dict]:
        resp = await self.http.get(f"/v1/health/service/{service}", params={"passing": "true"})
        resp.raise_for_status()
        return [{"id": e["Service"]["ID"],
                 "host": e["Service"]["Address"],
                 "port": e["Service"]["Port"],
                 "lang": (e["Service"].get("Meta") or {}).get("lang", "?")} for e in resp.json()]

    async def get_kv(self, key: str, index: int = 0, wait: str = "30s") -> tuple[str | None, int]:
        """读一个 key。index>0 时是「阻塞查询」：值没变就一直等到 wait 超时，变了马上返回。返回 (值, 新版本号)"""
        params = {"index": index, "wait": wait} if index else {}
        resp = await self.http.get(f"/v1/kv/{key}", params=params)
        new_index = int(resp.headers.get("X-Consul-Index", "0"))
        if resp.status_code == 404:
            return None, new_index
        resp.raise_for_status()
        raw = resp.json()[0]["Value"]                       # Consul 返回的值是 base64 编码的
        return (base64.b64decode(raw).decode("utf-8") if raw else ""), new_index
