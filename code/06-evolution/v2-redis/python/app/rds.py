"""v2 新增：Redis 连接。Python 版默认用 1 号库，Java 版用 0 号库，同一个 Redis 互不干扰"""
import os

import redis

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/1")
r = redis.from_url(REDIS_URL, decode_responses=True)
