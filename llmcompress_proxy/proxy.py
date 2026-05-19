"""
核心代理逻辑模块

提供透明代理功能，拦截OpenAI兼容API请求，转发到上游LLM，
拦截响应并进行压缩处理后返回。
"""

from __future__ import annotations

import asyncio
import json
import logging
import time
import uuid
from typing import Any, AsyncGenerator, Optional

import httpx

from .compressor import Compressor
from .config import Config
from .stats import StatsCollector
from .stream import StreamProcessor
from .utils import estimate_tokens, Timer

logger = logging.getLogger(__name__)


class ProxyHandler:
    """代理请求处理器

    拦截OpenAI兼容API的请求，转发到上游LLM服务，
    对响应进行智能压缩后返回给客户端。

    使用示例:
        handler = ProxyHandler(config, compressor, stats)
        response = await handler.handle_chat_completions(request_body, headers)
    """

    def __init__(
        self,
        config: Config,
        compressor: Compressor,
        stats: StatsCollector,
    ) -> None:
        """初始化代理处理器

        Args:
            config: 配置对象
            compressor: 压缩引擎
            stats: 统计收集器
        """
        self._config = config
        self._compressor = compressor
        self._stats = stats
        self._client: Optional[httpx.AsyncClient] = None

    async def _get_client(self) -> httpx.AsyncClient:
        """获取或创建HTTP客户端

        Returns:
            httpx异步客户端实例
        """
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(
                timeout=httpx.Timeout(
                    connect=30.0,
                    read=self._config.request_timeout,
                    write=30.0,
                    pool=30.0,
                ),
                follow_redirects=True,
            )
        return self._client

    async def close(self) -> None:
        """关闭HTTP客户端"""
        if self._client and not self._client.is_closed:
            await self._client.aclose()

    def _build_upstream_url(self, path: str) -> str:
        """构建上游请求URL

        Args:
            path: API路径

        Returns:
            完整的上游URL
        """
        upstream = self._config.upstream.rstrip('/')
        return f"{upstream}{path}"

    def _build_headers(self, original_headers: dict[str, str]) -> dict[str, str]:
        """构建转发请求的头部

        Args:
            original_headers: 原始请求头部

        Returns:
            转发请求的头部字典
        """
        headers = {}

        # 需要转发的头部
        forward_headers = {
            "content-type",
            "accept",
            "accept-encoding",
            "user-agent",
        }

        for key, value in original_headers.items():
            if key.lower() in forward_headers:
                headers[key] = value

        # 设置API密钥
        if self._config.api_key:
            headers["Authorization"] = f"Bearer {self._config.api_key}"

        return headers

    async def handle_chat_completions(
        self,
        body: dict[str, Any],
        headers: dict[str, str],
    ) -> dict[str, Any] | AsyncGenerator[bytes, None]:
        """处理 /v1/chat/completions 请求

        Args:
            body: 请求体
            headers: 请求头部

        Returns:
            非流式模式返回响应字典，流式模式返回异步字节生成器
        """
        request_id = str(uuid.uuid4())[:8]
        is_stream = body.get("stream", False)
        model = body.get("model", "unknown")

        logger.info(
            f"[{request_id}] 收到请求 | model={model} | stream={is_stream}"
        )

        start_time = time.time()

        if is_stream:
            return self._handle_stream_request(
                body, headers, request_id, model, start_time
            )
        else:
            return await self._handle_non_stream_request(
                body, headers, request_id, model, start_time
            )

    async def _handle_non_stream_request(
        self,
        body: dict[str, Any],
        headers: dict[str, str],
        request_id: str,
        model: str,
        start_time: float,
    ) -> dict[str, Any]:
        """处理非流式请求

        Args:
            body: 请求体
            headers: 请求头部
            request_id: 请求ID
            model: 模型名称
            start_time: 请求开始时间

        Returns:
            压缩后的响应字典
        """
        client = await self._get_client()
        url = self._build_upstream_url("/v1/chat/completions")
        fwd_headers = self._build_headers(headers)

        try:
            response = await client.post(url, json=body, headers=fwd_headers)
            response.raise_for_status()
            result = response.json()
        except httpx.HTTPStatusError as e:
            logger.error(f"[{request_id}] 上游返回错误: {e.response.status_code}")
            return {"error": {"message": f"上游服务错误: {e.response.status_code}", "type": "upstream_error"}}
        except httpx.RequestError as e:
            logger.error(f"[{request_id}] 请求上游失败: {e}")
            return {"error": {"message": f"连接上游服务失败: {e}", "type": "connection_error"}}

        # 提取并压缩内容
        original_content = ""
        compressed_content = ""

        if "choices" in result and result["choices"]:
            choice = result["choices"][0]
            original_content = choice.get("message", {}).get("content", "") or ""

            if self._config.compress_enabled and original_content:
                with Timer() as comp_timer:
                    comp_result = self._compressor.compress(original_content)
                compressed_content = comp_result.compressed_text
                compression_time = comp_timer.elapsed

                # 更新响应内容
                choice["message"]["content"] = compressed_content

                # 更新usage中的completion_tokens（估算）
                if "usage" in result:
                    original_tokens = estimate_tokens(original_content)
                    compressed_tokens = estimate_tokens(compressed_content)
                    result["usage"]["completion_tokens"] = compressed_tokens
                    result["usage"]["completion_tokens_details"] = {
                        "original_tokens": original_tokens,
                        "compressed_tokens": compressed_tokens,
                        "tokens_saved": original_tokens - compressed_tokens,
                    }
            else:
                compression_time = 0.0

            # 记录统计
            total_time = time.time() - start_time
            self._stats.record_request(
                request_id=request_id,
                original_tokens=estimate_tokens(original_content),
                compressed_tokens=estimate_tokens(compressed_content) if compressed_content else estimate_tokens(original_content),
                compression_time=compression_time,
                total_time=total_time,
                model=model,
                stream_mode=False,
            )

            logger.info(
                f"[{request_id}] 非流式请求完成 | "
                f"原始Token: {estimate_tokens(original_content)} | "
                f"压缩Token: {estimate_tokens(compressed_content) if compressed_content else estimate_tokens(original_content)} | "
                f"耗时: {total_time:.2f}s"
            )

        return result

    async def _handle_stream_request(
        self,
        body: dict[str, Any],
        headers: dict[str, str],
        request_id: str,
        model: str,
        start_time: float,
    ) -> AsyncGenerator[bytes, None]:
        """处理流式请求

        Args:
            body: 请求体
            headers: 请求头部
            request_id: 请求ID
            model: 模型名称
            start_time: 请求开始时间

        Yields:
            SSE格式的字节数据
        """
        client = await self._get_client()
        url = self._build_upstream_url("/v1/chat/completions")
        fwd_headers = self._build_headers(headers)

        # 设置流式请求
        stream_body = {**body, "stream": True}

        try:
            async with client.stream(
                "POST", url, json=stream_body, headers=fwd_headers
            ) as response:
                response.raise_for_status()

                processor = StreamProcessor(
                    self._compressor,
                    collect_full_response=True,
                )

                # 禁用压缩时直接透传
                if not self._config.compress_enabled:
                    async for chunk in response.aiter_bytes():
                        yield chunk
                    return

                # 逐行处理SSE流
                buffer = ""
                async for raw_bytes in response.aiter_bytes():
                    buffer += raw_bytes.decode("utf-8", errors="replace")

                    # 按行分割处理
                    while "\n" in buffer:
                        line, buffer = buffer.split("\n", 1)
                        async for output in processor.process_line(line):
                            yield output.encode("utf-8")

                # 处理剩余buffer
                if buffer.strip():
                    async for output in processor.process_line(buffer):
                        yield output.encode("utf-8")

                # 记录统计
                stream_stats = processor.get_stream_stats()
                total_time = time.time() - start_time
                self._stats.record_request(
                    request_id=request_id,
                    original_tokens=stream_stats["original_tokens"],
                    compressed_tokens=stream_stats["compressed_tokens"],
                    compression_time=stream_stats["processing_time"],
                    total_time=total_time,
                    model=model,
                    stream_mode=True,
                )

                logger.info(
                    f"[{request_id}] 流式请求完成 | "
                    f"chunks: {stream_stats['chunk_count']} | "
                    f"原始Token: {stream_stats['original_tokens']} | "
                    f"压缩Token: {stream_stats['compressed_tokens']} | "
                    f"耗时: {total_time:.2f}s"
                )

        except httpx.HTTPStatusError as e:
            error_msg = json.dumps({
                "error": {
                    "message": f"上游服务错误: {e.response.status_code}",
                    "type": "upstream_error",
                }
            }, ensure_ascii=False)
            yield f"data: {error_msg}\n\n".encode("utf-8")
            yield b"data: [DONE]\n\n"
        except httpx.RequestError as e:
            error_msg = json.dumps({
                "error": {
                    "message": f"连接上游服务失败: {e}",
                    "type": "connection_error",
                }
            }, ensure_ascii=False)
            yield f"data: {error_msg}\n\n".encode("utf-8")
            yield b"data: [DONE]\n\n"
