"""
压缩统计模块

提供线程安全的压缩统计数据收集和查询功能。
"""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass, field
from typing import Any


@dataclass
class RequestStats:
    """单次请求的统计数据

    Attributes:
        request_id: 请求ID
        timestamp: 请求时间戳
        original_tokens: 原始Token数量
        compressed_tokens: 压缩后Token数量
        compression_time: 压缩耗时（秒）
        total_time: 总请求耗时（秒）
        model: 使用的模型名称
        stream_mode: 是否为流式请求
    """
    request_id: str
    timestamp: float
    original_tokens: int
    compressed_tokens: int
    compression_time: float
    total_time: float
    model: str = ""
    stream_mode: bool = False


class StatsCollector:
    """压缩统计收集器（线程安全）

    收集并管理压缩相关的统计数据，支持多线程环境。

    使用示例:
        stats = StatsCollector()
        stats.record_request(
            request_id="req-001",
            original_tokens=1000,
            compressed_tokens=500,
            compression_time=0.05,
            total_time=2.3,
        )
        summary = stats.get_stats()
        print(summary)
    """

    def __init__(self, enabled: bool = True) -> None:
        """初始化统计收集器

        Args:
            enabled: 是否启用统计收集
        """
        self._enabled = enabled
        self._lock = threading.Lock()
        self._request_count: int = 0
        self._total_original_tokens: int = 0
        self._total_compressed_tokens: int = 0
        self._total_compression_time: float = 0.0
        self._total_request_time: float = 0.0
        self._start_time: float = time.time()
        self._request_history: list[RequestStats] = []
        # 最多保留最近1000条请求记录
        self._max_history: int = 1000

    @property
    def enabled(self) -> bool:
        """是否启用统计"""
        return self._enabled

    def record_request(
        self,
        request_id: str,
        original_tokens: int,
        compressed_tokens: int,
        compression_time: float,
        total_time: float,
        model: str = "",
        stream_mode: bool = False,
    ) -> None:
        """记录一次请求的统计数据

        Args:
            request_id: 请求唯一标识
            original_tokens: 原始Token数量
            compressed_tokens: 压缩后Token数量
            compression_time: 压缩处理耗时（秒）
            total_time: 总请求耗时（秒）
            model: 使用的模型名称
            stream_mode: 是否为流式请求
        """
        if not self._enabled:
            return

        stats = RequestStats(
            request_id=request_id,
            timestamp=time.time(),
            original_tokens=original_tokens,
            compressed_tokens=compressed_tokens,
            compression_time=compression_time,
            total_time=total_time,
            model=model,
            stream_mode=stream_mode,
        )

        with self._lock:
            self._request_count += 1
            self._total_original_tokens += original_tokens
            self._total_compressed_tokens += compressed_tokens
            self._total_compression_time += compression_time
            self._total_request_time += total_time
            self._request_history.append(stats)

            # 限制历史记录数量
            if len(self._request_history) > self._max_history:
                self._request_history = self._request_history[-self._max_history:]

    def get_stats(self) -> dict[str, Any]:
        """获取统计摘要

        Returns:
            包含统计信息的字典
        """
        with self._lock:
            uptime = time.time() - self._start_time
            avg_compression_time = (
                self._total_compression_time / self._request_count
                if self._request_count > 0
                else 0.0
            )
            avg_request_time = (
                self._total_request_time / self._request_count
                if self._request_count > 0
                else 0.0
            )
            savings_rate = (
                ((self._total_original_tokens - self._total_compressed_tokens)
                 / self._total_original_tokens * 100)
                if self._total_original_tokens > 0
                else 0.0
            )

            return {
                "enabled": self._enabled,
                "uptime_seconds": round(uptime, 2),
                "request_count": self._request_count,
                "total_original_tokens": self._total_original_tokens,
                "total_compressed_tokens": self._total_compressed_tokens,
                "total_tokens_saved": self._total_original_tokens - self._total_compressed_tokens,
                "savings_rate": round(savings_rate, 2),
                "avg_compression_time_ms": round(avg_compression_time * 1000, 2),
                "avg_request_time_ms": round(avg_request_time * 1000, 2),
                "requests_per_second": round(
                    self._request_count / uptime, 2
                ) if uptime > 0 else 0.0,
            }

    def get_recent_requests(self, limit: int = 10) -> list[dict[str, Any]]:
        """获取最近的请求记录

        Args:
            limit: 返回的记录数量上限

        Returns:
            最近的请求记录列表
        """
        with self._lock:
            recent = self._request_history[-limit:]
            return [
                {
                    "request_id": r.request_id,
                    "timestamp": r.timestamp,
                    "original_tokens": r.original_tokens,
                    "compressed_tokens": r.compressed_tokens,
                    "compression_time_ms": round(r.compression_time * 1000, 2),
                    "total_time_ms": round(r.total_time * 1000, 2),
                    "model": r.model,
                    "stream_mode": r.stream_mode,
                }
                for r in recent
            ]

    def reset(self) -> None:
        """重置所有统计数据"""
        with self._lock:
            self._request_count = 0
            self._total_original_tokens = 0
            self._total_compressed_tokens = 0
            self._total_compression_time = 0.0
            self._total_request_time = 0.0
            self._start_time = time.time()
            self._request_history.clear()
