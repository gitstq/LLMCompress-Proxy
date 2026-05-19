"""
工具函数模块

提供项目中常用的工具函数。
"""

from __future__ import annotations

import re
import time
from typing import Optional


def estimate_tokens(text: str) -> int:
    """估算文本的Token数量

    使用简单的字符级别估算，英文约4字符/token，中文约1.5字符/token。
    这是一个粗略估算，实际Token数量取决于具体的分词器。

    Args:
        text: 输入文本

    Returns:
        估算的Token数量
    """
    if not text:
        return 0

    # 统计中文字符数
    chinese_chars = len(re.findall(r'[\u4e00-\u9fff]', text))
    # 统计非中文字符数
    other_chars = len(text) - chinese_chars

    # 英文约4字符/token，中文约1.5字符/token
    tokens = int(other_chars / 4 + chinese_chars / 1.5)
    return max(tokens, 1)


def calculate_savings(original_tokens: int, compressed_tokens: int) -> float:
    """计算Token节省率

    Args:
        original_tokens: 原始Token数量
        compressed_tokens: 压缩后Token数量

    Returns:
        节省百分比 (0-100)
    """
    if original_tokens <= 0:
        return 0.0
    savings = ((original_tokens - compressed_tokens) / original_tokens) * 100
    return round(max(0.0, min(100.0, savings)), 2)


def format_elapsed_time(seconds: float) -> str:
    """格式化耗时显示

    Args:
        seconds: 秒数

    Returns:
        格式化的时间字符串
    """
    if seconds < 0.001:
        return f"{seconds * 1000000:.0f}us"
    elif seconds < 1:
        return f"{seconds * 1000:.1f}ms"
    elif seconds < 60:
        return f"{seconds:.2f}s"
    else:
        minutes = int(seconds // 60)
        secs = seconds % 60
        return f"{minutes}m {secs:.1f}s"


class Timer:
    """简单的计时器上下文管理器

    用于测量代码块的执行时间。

    使用示例:
        with Timer() as t:
            do_something()
        print(f"耗时: {t.elapsed:.3f}s")
    """

    def __init__(self) -> None:
        """初始化计时器"""
        self._start: float = 0.0
        self._end: float = 0.0
        self.elapsed: float = 0.0

    def __enter__(self) -> Timer:
        """进入上下文，开始计时"""
        self._start = time.perf_counter()
        return self

    def __exit__(self, *args: object) -> None:
        """退出上下文，停止计时"""
        self._end = time.perf_counter()
        self.elapsed = self._end - self._start


def safe_json_loads(text: str) -> Optional[dict]:
    """安全地解析JSON字符串

    Args:
        text: JSON字符串

    Returns:
        解析后的字典，解析失败返回None
    """
    import json
    try:
        return json.loads(text)
    except (json.JSONDecodeError, TypeError, ValueError):
        return None
