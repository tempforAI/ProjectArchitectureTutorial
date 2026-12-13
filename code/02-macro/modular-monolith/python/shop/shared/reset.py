"""演示用的「重置」事件：每个模块自己负责把自己的表恢复成初始数据。"""
from dataclasses import dataclass


@dataclass(frozen=True)
class ResetRequested:
    pass
