"""
压缩统计模块测试

测试StatsCollector类的统计收集、查询和重置功能。
"""

import time
import threading
import pytest

from llmcompress_proxy.stats import StatsCollector, RequestStats


class TestStatsCollection:
    """统计收集测试"""

    def test_record_single_request(self) -> None:
        """测试记录单次请求"""
        stats = StatsCollector()
        stats.record_request(
            request_id="req-001",
            original_tokens=1000,
            compressed_tokens=500,
            compression_time=0.05,
            total_time=2.0,
            model="gpt-4",
            stream_mode=False,
        )
        summary = stats.get_stats()
        assert summary["request_count"] == 1
        assert summary["total_original_tokens"] == 1000
        assert summary["total_compressed_tokens"] == 500
        assert summary["total_tokens_saved"] == 500

    def test_record_multiple_requests(self) -> None:
        """测试记录多次请求"""
        stats = StatsCollector()
        for i in range(5):
            stats.record_request(
                request_id=f"req-{i:03d}",
                original_tokens=1000,
                compressed_tokens=500,
                compression_time=0.05,
                total_time=2.0,
            )
        summary = stats.get_stats()
        assert summary["request_count"] == 5
        assert summary["total_original_tokens"] == 5000
        assert summary["total_compressed_tokens"] == 2500

    def test_savings_rate_calculation(self) -> None:
        """测试节省率计算"""
        stats = StatsCollector()
        stats.record_request(
            request_id="req-001",
            original_tokens=1000,
            compressed_tokens=300,
            compression_time=0.05,
            total_time=2.0,
        )
        summary = stats.get_stats()
        assert summary["savings_rate"] == 70.0

    def test_zero_tokens_savings(self) -> None:
        """测试零Token的节省率"""
        stats = StatsCollector()
        stats.record_request(
            request_id="req-001",
            original_tokens=0,
            compressed_tokens=0,
            compression_time=0.05,
            total_time=2.0,
        )
        summary = stats.get_stats()
        assert summary["savings_rate"] == 0.0

    def test_average_compression_time(self) -> None:
        """测试平均压缩时间"""
        stats = StatsCollector()
        stats.record_request("req-001", 1000, 500, 0.1, 2.0)
        stats.record_request("req-002", 1000, 500, 0.2, 3.0)
        summary = stats.get_stats()
        assert summary["avg_compression_time_ms"] == 150.0

    def test_average_request_time(self) -> None:
        """测试平均请求时间"""
        stats = StatsCollector()
        stats.record_request("req-001", 1000, 500, 0.1, 2.0)
        stats.record_request("req-002", 1000, 500, 0.1, 4.0)
        summary = stats.get_stats()
        assert summary["avg_request_time_ms"] == 3000.0


class TestStatsReset:
    """统计重置测试"""

    def test_reset_clears_all_stats(self) -> None:
        """测试重置清除所有统计"""
        stats = StatsCollector()
        stats.record_request("req-001", 1000, 500, 0.1, 2.0)
        stats.record_request("req-002", 1000, 500, 0.1, 2.0)

        stats.reset()
        summary = stats.get_stats()
        assert summary["request_count"] == 0
        assert summary["total_original_tokens"] == 0
        assert summary["total_compressed_tokens"] == 0
        assert summary["total_tokens_saved"] == 0

    def test_reset_then_record(self) -> None:
        """测试重置后重新记录"""
        stats = StatsCollector()
        stats.record_request("req-001", 1000, 500, 0.1, 2.0)
        stats.reset()
        stats.record_request("req-002", 2000, 800, 0.2, 3.0)

        summary = stats.get_stats()
        assert summary["request_count"] == 1
        assert summary["total_original_tokens"] == 2000
        assert summary["total_compressed_tokens"] == 800


class TestStatsDisabled:
    """统计禁用测试"""

    def test_disabled_stats_no_recording(self) -> None:
        """测试禁用时不记录"""
        stats = StatsCollector(enabled=False)
        stats.record_request("req-001", 1000, 500, 0.1, 2.0)
        summary = stats.get_stats()
        assert summary["request_count"] == 0
        assert summary["enabled"] is False

    def test_enabled_property(self) -> None:
        """测试enabled属性"""
        stats_enabled = StatsCollector(enabled=True)
        assert stats_enabled.enabled is True

        stats_disabled = StatsCollector(enabled=False)
        assert stats_disabled.enabled is False


class TestRecentRequests:
    """最近请求记录测试"""

    def test_get_recent_requests(self) -> None:
        """测试获取最近请求"""
        stats = StatsCollector()
        for i in range(5):
            stats.record_request(
                request_id=f"req-{i:03d}",
                original_tokens=1000,
                compressed_tokens=500,
                compression_time=0.1,
                total_time=2.0,
                model=f"model-{i}",
                stream_mode=(i % 2 == 0),
            )

        recent = stats.get_recent_requests(limit=3)
        assert len(recent) == 3
        # 应该是最近的3条
        assert recent[0]["request_id"] == "req-002"
        assert recent[1]["request_id"] == "req-003"
        assert recent[2]["request_id"] == "req-004"

    def test_recent_request_fields(self) -> None:
        """测试最近请求记录的字段"""
        stats = StatsCollector()
        stats.record_request(
            request_id="req-001",
            original_tokens=1000,
            compressed_tokens=500,
            compression_time=0.1,
            total_time=2.0,
            model="gpt-4",
            stream_mode=True,
        )

        recent = stats.get_recent_requests(limit=1)
        assert len(recent) == 1
        req = recent[0]
        assert req["request_id"] == "req-001"
        assert req["original_tokens"] == 1000
        assert req["compressed_tokens"] == 500
        assert req["compression_time_ms"] == 100.0
        assert req["total_time_ms"] == 2000.0
        assert req["model"] == "gpt-4"
        assert req["stream_mode"] is True

    def test_recent_requests_empty(self) -> None:
        """测试无请求时的最近记录"""
        stats = StatsCollector()
        recent = stats.get_recent_requests()
        assert recent == []


class TestThreadSafety:
    """线程安全测试"""

    def test_concurrent_recording(self) -> None:
        """测试并发记录"""
        stats = StatsCollector()
        num_threads = 10
        requests_per_thread = 100

        def worker() -> None:
            for i in range(requests_per_thread):
                stats.record_request(
                    request_id=f"req-{threading.current_thread().ident}-{i}",
                    original_tokens=100,
                    compressed_tokens=50,
                    compression_time=0.01,
                    total_time=1.0,
                )

        threads = [threading.Thread(target=worker) for _ in range(num_threads)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        summary = stats.get_stats()
        expected_count = num_threads * requests_per_thread
        assert summary["request_count"] == expected_count
        assert summary["total_original_tokens"] == expected_count * 100
        assert summary["total_compressed_tokens"] == expected_count * 50

    def test_concurrent_read_write(self) -> None:
        """测试并发读写"""
        stats = StatsCollector()
        stop_event = threading.Event()

        def writer() -> None:
            i = 0
            while not stop_event.is_set():
                stats.record_request(
                    request_id=f"req-w-{i}",
                    original_tokens=100,
                    compressed_tokens=50,
                    compression_time=0.01,
                    total_time=1.0,
                )
                i += 1

        def reader() -> None:
            while not stop_event.is_set():
                summary = stats.get_stats()
                assert isinstance(summary, dict)
                assert summary["request_count"] >= 0

        threads = [
            threading.Thread(target=writer),
            threading.Thread(target=writer),
            threading.Thread(target=reader),
            threading.Thread(target=reader),
        ]

        for t in threads:
            t.start()

        time.sleep(0.5)
        stop_event.set()

        for t in threads:
            t.join()

        summary = stats.get_stats()
        assert summary["request_count"] > 0


class TestStatsStructure:
    """统计数据结构测试"""

    def test_stats_dict_keys(self) -> None:
        """测试统计字典的键"""
        stats = StatsCollector()
        summary = stats.get_stats()
        expected_keys = {
            "enabled",
            "uptime_seconds",
            "request_count",
            "total_original_tokens",
            "total_compressed_tokens",
            "total_tokens_saved",
            "savings_rate",
            "avg_compression_time_ms",
            "avg_request_time_ms",
            "requests_per_second",
        }
        assert set(summary.keys()) == expected_keys

    def test_no_requests_stats(self) -> None:
        """测试无请求时的统计"""
        stats = StatsCollector()
        summary = stats.get_stats()
        assert summary["request_count"] == 0
        assert summary["total_original_tokens"] == 0
        assert summary["total_compressed_tokens"] == 0
        assert summary["total_tokens_saved"] == 0
        assert summary["savings_rate"] == 0.0
        assert summary["avg_compression_time_ms"] == 0.0
        assert summary["avg_request_time_ms"] == 0.0
        assert summary["uptime_seconds"] >= 0
