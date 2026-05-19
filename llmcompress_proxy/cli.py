"""
CLI入口模块

提供命令行接口启动LLMCompress-Proxy服务。
"""

from __future__ import annotations

import argparse
import logging
import sys

from . import __version__
from .config import Config, CompressionLevel


def build_parser() -> argparse.ArgumentParser:
    """构建命令行参数解析器

    Returns:
        配置好的ArgumentParser实例
    """
    parser = argparse.ArgumentParser(
        prog="llmcompress-proxy",
        description="LLMCompress-Proxy - 轻量级LLM输出智能流式压缩代理引擎",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
使用示例:
  # 基本启动（默认端口8080，中等压缩）
  llmcompress-proxy -k YOUR_API_KEY

  # 指定上游和端口
  llmcompress-proxy -u https://api.your-llm.com -p 9090 -k YOUR_API_KEY

  # 使用激进压缩
  llmcompress-proxy -l aggressive -k YOUR_API_KEY

  # 禁用压缩（直通模式）
  llmcompress-proxy --no-compress -k YOUR_API_KEY

  # 查看实时统计
  llmcompress-proxy --stats -k YOUR_API_KEY
        """,
    )

    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )

    parser.add_argument(
        "--host",
        type=str,
        default="0.0.0.0",
        help="监听地址 (默认: 0.0.0.0)",
    )

    parser.add_argument(
        "-p", "--port",
        type=int,
        default=8080,
        help="代理端口 (默认: 8080)",
    )

    parser.add_argument(
        "-u", "--upstream",
        type=str,
        default="https://api.openai.com",
        help="上游LLM API地址 (默认: https://api.openai.com)",
    )

    parser.add_argument(
        "-k", "--api-key",
        type=str,
        default="",
        help="API密钥 (也可通过环境变量 LLM_API_KEY 设置)",
    )

    parser.add_argument(
        "-l", "--level",
        type=str,
        default="medium",
        choices=["light", "medium", "aggressive", "max"],
        help="压缩级别 (默认: medium)",
    )

    parser.add_argument(
        "--no-compress",
        action="store_true",
        default=False,
        help="禁用压缩（直通模式）",
    )

    parser.add_argument(
        "--stats",
        action="store_true",
        default=False,
        help="启用实时统计显示",
    )

    parser.add_argument(
        "--log-level",
        type=str,
        default="info",
        choices=["debug", "info", "warning", "error"],
        help="日志级别 (默认: info)",
    )

    return parser


def main() -> None:
    """CLI主入口函数"""
    parser = build_parser()
    args = parser.parse_args()

    # 配置日志
    log_level = getattr(logging, args.log_level.upper(), logging.INFO)
    logging.basicConfig(
        level=log_level,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    # 构建配置
    config = Config.from_env()

    # CLI参数覆盖环境变量
    config.host = args.host
    config.port = args.port
    config.upstream = args.upstream
    if args.api_key:
        config.api_key = args.api_key
    config.compression_level = CompressionLevel.from_string(args.level)
    config.compress_enabled = not args.no_compress
    config.stats_enabled = True  # 始终启用统计收集

    # 验证配置
    errors = config.validate()
    if errors:
        logging.error("配置验证失败:")
        for error in errors:
            logging.error(f"  - {error}")
        sys.exit(1)

    # 检查API密钥
    if not config.api_key:
        logging.warning(
            "未设置API密钥，请通过 --api-key 参数或 LLM_API_KEY 环境变量设置"
        )

    # 启动服务
    import uvicorn
    from .server import create_app

    app = create_app(config)

    logging.info("正在启动 LLMCompress-Proxy 服务...")
    logging.info(f"  访问地址: http://{config.host}:{config.port}")
    logging.info(f"  统计页面: http://{config.host}:{config.port}/stats")
    logging.info(f"  健康检查: http://{config.host}:{config.port}/health")

    try:
        uvicorn.run(
            app,
            host=config.host,
            port=config.port,
            log_level=args.log_level,
        )
    except KeyboardInterrupt:
        logging.info("收到中断信号，正在关闭服务...")
    except Exception as e:
        logging.error(f"服务启动失败: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
