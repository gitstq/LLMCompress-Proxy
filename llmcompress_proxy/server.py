"""
FastAPI主服务模块

提供LLMCompress-Proxy的HTTP服务，包括代理路由、统计查询和健康检查。
"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from typing import Any, AsyncGenerator

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse

from .compressor import Compressor
from .config import Config, CompressionLevel
from .proxy import ProxyHandler
from .stats import StatsCollector

logger = logging.getLogger(__name__)


def create_app(config: Config | None = None) -> FastAPI:
    """创建FastAPI应用实例

    Args:
        config: 配置对象，为None时使用默认配置

    Returns:
        FastAPI应用实例
    """
    if config is None:
        config = Config.from_env()

    # 初始化组件
    compressor = Compressor(config.compression_level)
    stats = StatsCollector(enabled=config.stats_enabled)
    proxy_handler = ProxyHandler(config, compressor, stats)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
        """应用生命周期管理"""
        logger.info("LLMCompress-Proxy 启动中...")
        logger.info(f"  上游地址: {config.upstream}")
        logger.info(f"  监听地址: {config.host}:{config.port}")
        logger.info(f"  压缩级别: {config.compression_level.value}")
        logger.info(f"  压缩状态: {'启用' if config.compress_enabled else '禁用'}")
        logger.info(f"  统计状态: {'启用' if config.stats_enabled else '禁用'}")
        yield
        # 清理资源
        await proxy_handler.close()
        logger.info("LLMCompress-Proxy 已关闭")

    app = FastAPI(
        title="LLMCompress-Proxy",
        description="轻量级LLM输出智能流式压缩代理引擎",
        version="1.0.0",
        lifespan=lifespan,
    )

    # CORS中间件
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.get("/")
    async def root() -> dict[str, Any]:
        """根路径 - 返回服务状态"""
        return {
            "service": "LLMCompress-Proxy",
            "version": "1.0.0",
            "status": "running",
            "compression_level": config.compression_level.value,
            "compress_enabled": config.compress_enabled,
            "upstream": config.upstream,
        }

    @app.get("/health")
    async def health_check() -> dict[str, str]:
        """健康检查端点"""
        return {"status": "healthy"}

    @app.get("/stats")
    async def get_stats() -> dict[str, Any]:
        """获取压缩统计信息"""
        stats_data = stats.get_stats()
        stats_data["recent_requests"] = stats.get_recent_requests(limit=10)
        return stats_data

    @app.post("/stats/reset")
    async def reset_stats() -> dict[str, str]:
        """重置统计数据"""
        stats.reset()
        return {"message": "统计数据已重置"}

    @app.post("/v1/chat/completions")
    async def chat_completions(request: Request) -> Response:
        """代理 /v1/chat/completions 端点

        拦截OpenAI兼容的chat completion请求，转发到上游LLM，
        对响应进行压缩后返回。
        """
        try:
            body = await request.json()
        except Exception:
            return JSONResponse(
                status_code=400,
                content={"error": {"message": "无效的请求体", "type": "invalid_request_error"}},
            )

        # 检查是否为流式请求
        is_stream = body.get("stream", False)

        # 获取请求头
        headers = dict(request.headers)

        if is_stream:
            # 流式响应
            result = await proxy_handler.handle_chat_completions(body, headers)
            return StreamingResponse(
                content=result,
                media_type="text/event-stream",
                headers={
                    "Cache-Control": "no-cache",
                    "Connection": "keep-alive",
                    "X-Accel-Buffering": "no",
                },
            )
        else:
            # 非流式响应
            result = await proxy_handler.handle_chat_completions(body, headers)
            if isinstance(result, dict) and "error" in result:
                status_code = 502
                return JSONResponse(status_code=status_code, content=result)
            return JSONResponse(content=result)

    return app
