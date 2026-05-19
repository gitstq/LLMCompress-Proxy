"""
SSE流式处理测试模块

测试StreamProcessor类的SSE解析、压缩和重组功能。
"""

import asyncio
import json
import pytest

from llmcompress_proxy.compressor import Compressor
from llmcompress_proxy.config import CompressionLevel
from llmcompress_proxy.stream import StreamProcessor, SSEChunk


class TestSSEParsing:
    """SSE解析测试"""

    def test_parse_data_line(self) -> None:
        """测试解析data行"""
        processor = StreamProcessor(Compressor(CompressionLevel.MEDIUM))
        line = 'data: {"id":"test","choices":[]}'
        chunk = processor.parse_sse_line(line)
        assert chunk is not None
        assert not chunk.is_done
        assert chunk.parsed is not None
        assert chunk.parsed["id"] == "test"

    def test_parse_done_signal(self) -> None:
        """测试解析[DONE]信号"""
        processor = StreamProcessor(Compressor(CompressionLevel.MEDIUM))
        line = "data: [DONE]"
        chunk = processor.parse_sse_line(line)
        assert chunk is not None
        assert chunk.is_done

    def test_parse_empty_line(self) -> None:
        """测试解析空行"""
        processor = StreamProcessor(Compressor(CompressionLevel.MEDIUM))
        chunk = processor.parse_sse_line("")
        assert chunk is None

    def test_parse_comment_line(self) -> None:
        """测试解析注释行"""
        processor = StreamProcessor(Compressor(CompressionLevel.MEDIUM))
        chunk = processor.parse_sse_line(": this is a comment")
        assert chunk is None

    def test_parse_non_data_line(self) -> None:
        """测试解析非data行"""
        processor = StreamProcessor(Compressor(CompressionLevel.MEDIUM))
        chunk = processor.parse_sse_line("event: message")
        assert chunk is None

    def test_parse_invalid_json(self) -> None:
        """测试解析无效JSON"""
        processor = StreamProcessor(Compressor(CompressionLevel.MEDIUM))
        line = "data: not valid json"
        chunk = processor.parse_sse_line(line)
        assert chunk is not None
        assert not chunk.is_done
        assert chunk.parsed is None


class TestContentExtraction:
    """内容提取测试"""

    def test_extract_content_from_delta(self) -> None:
        """测试从delta中提取内容"""
        processor = StreamProcessor(Compressor(CompressionLevel.MEDIUM))
        data = json.dumps({
            "id": "test",
            "choices": [{
                "delta": {"content": "Hello world"},
                "index": 0,
            }]
        })
        chunk = SSEChunk(data=data, parsed=json.loads(data))
        content = processor.extract_content(chunk)
        assert content == "Hello world"

    def test_extract_empty_content(self) -> None:
        """测试提取空内容"""
        processor = StreamProcessor(Compressor(CompressionLevel.MEDIUM))
        data = json.dumps({
            "id": "test",
            "choices": [{
                "delta": {},
                "index": 0,
            }]
        })
        chunk = SSEChunk(data=data, parsed=json.loads(data))
        content = processor.extract_content(chunk)
        assert content == ""

    def test_extract_from_done_chunk(self) -> None:
        """测试从DONE chunk提取内容"""
        processor = StreamProcessor(Compressor(CompressionLevel.MEDIUM))
        chunk = SSEChunk(data="[DONE]", is_done=True)
        content = processor.extract_content(chunk)
        assert content == ""

    def test_extract_from_unparsed_chunk(self) -> None:
        """测试从未解析的chunk提取内容"""
        processor = StreamProcessor(Compressor(CompressionLevel.MEDIUM))
        chunk = SSEChunk(data="some text", parsed=None)
        content = processor.extract_content(chunk)
        assert content == ""


class TestSSERebuild:
    """SSE重建测试"""

    def test_rebuild_done_signal(self) -> None:
        """测试重建DONE信号"""
        processor = StreamProcessor(Compressor(CompressionLevel.MEDIUM))
        chunk = SSEChunk(data="[DONE]", is_done=True)
        result = processor.rebuild_sse_data(chunk, "")
        assert result == "data: [DONE]\n\n"

    def test_rebuild_with_new_content(self) -> None:
        """测试用新内容重建SSE数据"""
        processor = StreamProcessor(Compressor(CompressionLevel.MEDIUM))
        original_data = json.dumps({
            "id": "test",
            "choices": [{
                "delta": {"content": "original"},
                "index": 0,
            }]
        })
        chunk = SSEChunk(data=original_data, parsed=json.loads(original_data))
        result = processor.rebuild_sse_data(chunk, "compressed")
        assert "compressed" in result
        assert result.startswith("data: ")
        assert result.endswith("\n\n")

    def test_rebuild_unparsed_chunk(self) -> None:
        """测试重建未解析的chunk"""
        processor = StreamProcessor(Compressor(CompressionLevel.MEDIUM))
        chunk = SSEChunk(data="raw data", parsed=None)
        result = processor.rebuild_sse_data(chunk, "new")
        assert "raw data" in result


class TestStreamProcessing:
    """流式处理集成测试"""

    @pytest.mark.asyncio
    async def test_process_single_line(self) -> None:
        """测试处理单行SSE数据"""
        processor = StreamProcessor(Compressor(CompressionLevel.MEDIUM))
        line = 'data: {"id":"test","choices":[{"delta":{"content":"Basically, hello"},"index":0}]}'
        outputs = []
        async for output in processor.process_line(line):
            outputs.append(output)
        assert len(outputs) > 0
        # 填充词应该被去除
        assert "basically" not in outputs[0].lower()

    @pytest.mark.asyncio
    async def test_process_done_line(self) -> None:
        """测试处理DONE行"""
        processor = StreamProcessor(Compressor(CompressionLevel.MEDIUM))
        line = "data: [DONE]"
        outputs = []
        async for output in processor.process_line(line):
            outputs.append(output)
        assert len(outputs) == 1
        assert "[DONE]" in outputs[0]

    @pytest.mark.asyncio
    async def test_process_empty_line(self) -> None:
        """测试处理空行"""
        processor = StreamProcessor(Compressor(CompressionLevel.MEDIUM))
        line = ""
        outputs = []
        async for output in processor.process_line(line):
            outputs.append(output)
        # 空行应该产生换行输出
        assert len(outputs) == 1
        assert outputs[0] == "\n"

    @pytest.mark.asyncio
    async def test_process_full_stream(self) -> None:
        """测试处理完整SSE流"""
        processor = StreamProcessor(Compressor(CompressionLevel.MEDIUM))

        async def mock_stream():
            lines = [
                'data: {"id":"test","choices":[{"delta":{"role":"assistant"},"index":0}]}',
                'data: {"id":"test","choices":[{"delta":{"content":"Basically, "},"index":0}]}',
                'data: {"id":"test","choices":[{"delta":{"content":"the answer is 42."},"index":0}]}',
                'data: {"id":"test","choices":[{"delta":{},"index":0,"finish_reason":"stop"}]}',
                'data: [DONE]',
            ]
            for line in lines:
                yield line

        outputs = []
        async for output in processor.process_stream(mock_stream()):
            outputs.append(output)

        assert len(outputs) > 0
        # 最后一个应该是DONE
        assert "[DONE]" in outputs[-1]

    @pytest.mark.asyncio
    async def test_stream_stats(self) -> None:
        """测试流式统计"""
        processor = StreamProcessor(Compressor(CompressionLevel.MEDIUM))

        async def mock_stream():
            yield 'data: {"id":"test","choices":[{"delta":{"content":"Hello world"},"index":0}]}'
            yield 'data: [DONE]'

        async for _ in processor.process_stream(mock_stream()):
            pass

        stats = processor.get_stream_stats()
        assert stats["chunk_count"] > 0
        assert stats["original_length"] > 0


class TestProcessorReset:
    """处理器重置测试"""

    @pytest.mark.asyncio
    async def test_reset_clears_state(self) -> None:
        """测试重置清除状态"""
        processor = StreamProcessor(Compressor(CompressionLevel.MEDIUM))

        async def mock_stream():
            yield 'data: {"id":"test","choices":[{"delta":{"content":"test"},"index":0}]}'
            yield 'data: [DONE]'

        async for _ in processor.process_stream(mock_stream()):
            pass

        # 重置
        processor.reset()
        stats = processor.get_stream_stats()
        assert stats["chunk_count"] == 0
        assert stats["original_length"] == 0
