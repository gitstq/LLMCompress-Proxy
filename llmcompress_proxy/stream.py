"""
SSE流式处理模块

提供Server-Sent Events (SSE)数据流的解析、压缩和重组功能。
"""

from __future__ import annotations

import json
import re
import time
from dataclasses import dataclass
from typing import AsyncGenerator, Optional

from .compressor import Compressor, CompressionResult
from .utils import estimate_tokens


@dataclass
class SSEChunk:
    """SSE数据块

    Attributes:
        data: 原始data字段内容
        is_done: 是否为结束信号
        parsed: 解析后的JSON对象（如果可解析）
    """
    data: str
    is_done: bool = False
    parsed: Optional[dict] = None


class StreamProcessor:
    """SSE流式处理器

    解析SSE数据流，实时压缩每个chunk的内容，并重新组装为SSE格式输出。

    使用示例:
        processor = StreamProcessor(compressor)

        # 处理SSE行
        for line in sse_lines:
            async for output in processor.process_line(line):
                print(output)
    """

    # SSE数据行正则
    SSE_DATA_PATTERN = re.compile(r'^data:\s*(.+)$')

    def __init__(
        self,
        compressor: Compressor,
        collect_full_response: bool = True,
    ) -> None:
        """初始化流式处理器

        Args:
            compressor: 压缩引擎实例
            collect_full_response: 是否收集完整响应用于统计
        """
        self._compressor = compressor
        self._collect_full_response = collect_full_response
        self._full_content: str = ""
        self._full_compressed: str = ""
        self._chunk_count: int = 0
        self._start_time: float = 0.0

    def reset(self) -> None:
        """重置处理器状态"""
        self._full_content = ""
        self._full_compressed = ""
        self._chunk_count = 0
        self._start_time = 0.0

    def parse_sse_line(self, line: str) -> Optional[SSEChunk]:
        """解析单行SSE数据

        Args:
            line: SSE格式的一行文本

        Returns:
            解析后的SSEChunk，如果行不是数据行则返回None
        """
        line = line.strip()

        # 空行或注释行跳过
        if not line or line.startswith(':'):
            return None

        # 匹配data:开头的行
        match = self.SSE_DATA_PATTERN.match(line)
        if not match:
            return None

        data = match.group(1).strip()

        # 检查是否为结束信号
        if data == "[DONE]":
            return SSEChunk(data=data, is_done=True)

        # 尝试解析JSON
        parsed = None
        try:
            parsed = json.loads(data)
        except (json.JSONDecodeError, TypeError):
            pass

        return SSEChunk(data=data, is_done=False, parsed=parsed)

    def extract_content(self, chunk: SSEChunk) -> str:
        """从SSE chunk中提取文本内容

        支持OpenAI兼容的chat completion流式格式。

        Args:
            chunk: SSE数据块

        Returns:
            提取的文本内容，如果没有内容则返回空字符串
        """
        if chunk.is_done or not chunk.parsed:
            return ""

        try:
            choices = chunk.parsed.get("choices", [])
            if choices:
                delta = choices[0].get("delta", {})
                return delta.get("content", "")
        except (AttributeError, IndexError, TypeError):
            pass

        return ""

    def compress_chunk_content(self, content: str) -> str:
        """压缩单个chunk的内容

        注意：流式模式下，单个chunk可能只包含部分文本，
        因此压缩是轻量级的，主要去除明显的填充词。

        Args:
            content: chunk中的文本内容

        Returns:
            压缩后的文本
        """
        if not content or not content.strip():
            return content

        # 流式模式下只做轻量级处理
        # 去除开头的填充词
        result = self._compressor._remove_filler_words(content)
        return result

    def rebuild_sse_data(self, chunk: SSEChunk, new_content: str) -> str:
        """重建SSE数据行

        将压缩后的内容重新组装为SSE格式。

        Args:
            chunk: 原始SSE数据块
            new_content: 压缩后的内容

        Returns:
            SSE格式的数据行字符串
        """
        if chunk.is_done:
            return "data: [DONE]\n\n"

        if not chunk.parsed:
            # 无法解析的JSON，原样返回
            return f"data: {chunk.data}\n\n"

        # 构建新的响应对象
        new_parsed = json.loads(json.dumps(chunk.parsed))  # 深拷贝

        # 更新content
        try:
            choices = new_parsed.get("choices", [])
            if choices:
                delta = choices[0].get("delta", {})
                delta["content"] = new_content
        except (AttributeError, IndexError, TypeError):
            pass

        return f"data: {json.dumps(new_parsed, ensure_ascii=False)}\n\n"

    async def process_line(self, line: str) -> AsyncGenerator[str, None]:
        """处理单行SSE数据

        解析、压缩并重新组装SSE数据行。

        Args:
            line: SSE格式的一行文本

        Yields:
            处理后的SSE数据行
        """
        chunk = self.parse_sse_line(line)
        if chunk is None:
            # 非数据行，原样输出（保持SSE格式中的空行等）
            if line.strip() == "":
                yield "\n"
            return

        if chunk.is_done:
            yield self.rebuild_sse_data(chunk, "")
            return

        # 提取内容
        content = self.extract_content(chunk)
        if not content:
            # 没有内容变化，原样输出
            yield f"data: {chunk.data}\n\n"
            return

        # 记录统计
        if self._chunk_count == 0:
            self._start_time = time.time()
        self._chunk_count += 1
        self._full_content += content

        # 压缩内容
        compressed = self.compress_chunk_content(content)
        self._full_compressed += compressed

        # 重建SSE数据
        yield self.rebuild_sse_data(chunk, compressed)

    async def process_stream(
        self,
        lines: AsyncGenerator[str, None],
    ) -> AsyncGenerator[str, None]:
        """处理完整的SSE数据流

        Args:
            lines: SSE数据行的异步生成器

        Yields:
            处理后的SSE数据行
        """
        self.reset()

        async for line in lines:
            async for output in self.process_line(line):
                yield output

    def get_stream_stats(self) -> dict:
        """获取当前流的处理统计

        Returns:
            包含统计信息的字典
        """
        original_tokens = estimate_tokens(self._full_content)
        compressed_tokens = estimate_tokens(self._full_compressed)

        return {
            "chunk_count": self._chunk_count,
            "original_length": len(self._full_content),
            "compressed_length": len(self._full_compressed),
            "original_tokens": original_tokens,
            "compressed_tokens": compressed_tokens,
            "compression_ratio": (
                round((1 - compressed_tokens / original_tokens) * 100, 2)
                if original_tokens > 0
                else 0.0
            ),
            "processing_time": round(time.time() - self._start_time, 4)
            if self._start_time > 0
            else 0.0,
        }
