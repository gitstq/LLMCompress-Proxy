"""
配置管理模块

提供全局配置管理，支持从环境变量和CLI参数加载配置。
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from enum import Enum
from typing import Optional


class CompressionLevel(Enum):
    """压缩级别枚举"""
    LIGHT = "light"           # 轻度压缩 ~30%
    MEDIUM = "medium"         # 中度压缩 ~50%
    AGGRESSIVE = "aggressive" # 激进压缩 ~70%
    MAX = "max"               # 最大压缩 ~85%

    @classmethod
    def from_string(cls, value: str) -> CompressionLevel:
        """从字符串创建压缩级别

        Args:
            value: 压缩级别字符串

        Returns:
            对应的压缩级别枚举值

        Raises:
            ValueError: 当传入无效的压缩级别时
        """
        value = value.lower().strip()
        for level in cls:
            if level.value == value:
                return level
        raise ValueError(
            f"无效的压缩级别: {value}，"
            f"可选值: {[l.value for l in cls]}"
        )


@dataclass
class Config:
    """全局配置类

    管理代理服务的所有配置项，支持从环境变量和CLI参数初始化。

    Attributes:
        host: 监听地址
        port: 代理端口
        upstream: 上游LLM API地址
        api_key: API密钥
        compression_level: 压缩级别
        compress_enabled: 是否启用压缩
        stats_enabled: 是否启用统计
        request_timeout: 请求超时时间（秒）
    """
    host: str = "0.0.0.0"
    port: int = 8080
    upstream: str = "https://api.openai.com"
    api_key: str = ""
    compression_level: CompressionLevel = CompressionLevel.MEDIUM
    compress_enabled: bool = True
    stats_enabled: bool = True
    request_timeout: int = 120

    @classmethod
    def from_env(cls) -> Config:
        """从环境变量加载配置

        环境变量优先级低于CLI参数，用于设置默认值。

        Returns:
            加载了环境变量的配置实例
        """
        config = cls()

        # 从环境变量读取
        if env_host := os.environ.get("LLM_PROXY_HOST"):
            config.host = env_host
        if env_port := os.environ.get("LLM_PROXY_PORT"):
            try:
                config.port = int(env_port)
            except ValueError:
                pass
        if env_upstream := os.environ.get("LLM_UPSTREAM"):
            config.upstream = env_upstream
        if env_key := os.environ.get("LLM_API_KEY"):
            config.api_key = env_key
        if env_level := os.environ.get("LLM_COMPRESS_LEVEL"):
            try:
                config.compression_level = CompressionLevel.from_string(env_level)
            except ValueError:
                pass
        if env_no_compress := os.environ.get("LLM_NO_COMPRESS"):
            config.compress_enabled = env_no_compress.lower() not in ("true", "1", "yes")
        if env_timeout := os.environ.get("LLM_REQUEST_TIMEOUT"):
            try:
                config.request_timeout = int(env_timeout)
            except ValueError:
                pass

        return config

    def validate(self) -> list[str]:
        """验证配置有效性

        Returns:
            错误消息列表，空列表表示配置有效
        """
        errors: list[str] = []

        if self.port < 1 or self.port > 65535:
            errors.append(f"无效的端口号: {self.port}，应在1-65535范围内")

        if not self.upstream:
            errors.append("上游API地址不能为空")

        if self.upstream and not (
            self.upstream.startswith("http://") or self.upstream.startswith("https://")
        ):
            errors.append(f"上游API地址必须以 http:// 或 https:// 开头: {self.upstream}")

        if self.request_timeout < 1:
            errors.append(f"请求超时时间必须大于0: {self.request_timeout}")

        return errors

    def is_valid(self) -> bool:
        """检查配置是否有效

        Returns:
            配置是否有效
        """
        return len(self.validate()) == 0
