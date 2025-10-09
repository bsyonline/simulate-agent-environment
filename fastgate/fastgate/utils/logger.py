"""
日志配置模块 - 使用loguru提供统一的日志格式和工具
"""

import sys
import os
from typing import Optional
from loguru import logger


def setup_logging(
        level: str = "INFO",
        log_file: Optional[str] = None,
        rotation: str = "500 MB",
        retention: str = "30 days",
        compression: str = "zip",
        format_type: str = "colored"
) -> None:
    """
    设置loguru日志配置

    Args:
        level: 日志级别 (DEBUG, INFO, WARNING, ERROR, CRITICAL)
        log_file: 日志文件路径
        rotation: 日志轮转策略 ("500 MB", "1 week", "10000 lines", etc.)
        retention: 日志保留策略 ("30 days", "3 months", etc.)
        compression: 日志压缩格式 ("zip", "gz", etc.)
        format_type: 日志格式类型 ("colored", "json", "simple")
    """
    # 移除默认的handler
    logger.remove()
    
    # 定义不同格式的日志模板
    formats = {
        "colored": (
            "<green>{time:YYYY-MM-DD HH:mm:ss.SSS}</green> | "
            "<level>{level: <8}</level> | "
            "<cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> - "
            "<level>{message}</level>"
        ),
        "json": (
            "{"
            "\"time\": \"{time:YYYY-MM-DD HH:mm:ss.SSS}\", "
            "\"level\": \"{level}\", "
            "\"name\": \"{name}\", "
            "\"function\": \"{function}\", "
            "\"line\": {line}, "
            "\"message\": \"{message}\""
            "}"
        ),
        "simple": (
            "{time:YYYY-MM-DD HH:mm:ss.SSS} | {level: <8} | {name}:{function}:{line} - {message}"
        )
    }
    
    # 添加控制台handler
    log_format = formats.get(format_type, formats["colored"])
    logger.add(
        sys.stdout,
        level=level,
        format=log_format,
        colorize=True
    )
    
    # 如果指定了日志文件，添加文件handler
    if log_file:
        # 确保日志目录存在
        log_dir = os.path.dirname(log_file)
        if log_dir and not os.path.exists(log_dir):
            os.makedirs(log_dir)
            
        # 添加文件handler
        logger.add(
            log_file,
            level=level,
            format=formats["json"] if format_type == "json" else formats["simple"],
            rotation=rotation,
            retention=retention,
            compression=compression,
            enqueue=True  # 线程安全
        )


def get_logger(name: str = None) -> "logger":
    """获取logger实例"""
    return logger


def log_request_start(request_id: str, method: str, path: str, **kwargs):
    """记录请求开始"""
    logger.info(f"🚀 请求开始 | {method} {path} | request_id={request_id}", 
                method=method, path=path, request_id=request_id, **kwargs)


def log_request_end(request_id: str, status_code: int, duration: float, **kwargs):
    """记录请求结束"""
    status_emoji = "✅" if status_code < 400 else "❌"
    logger.info(f"{status_emoji} 请求结束 | {status_code} | 耗时: {duration:.3f}s | request_id={request_id}",
                status_code=status_code, duration=duration, request_id=request_id, **kwargs)


def log_websocket_event(event_type: str, client_id: str, message: str = "", **kwargs):
    """记录WebSocket事件"""
    logger.info(f"WebSocket {event_type} | 客户端: {client_id} | {message}",
                event_type=event_type, client_id=client_id, websocket_message=message, **kwargs)


# 默认配置
if __name__ != "__main__":
    # 从环境变量获取配置
    log_level = os.getenv("LOG_LEVEL", "INFO")
    log_file = os.getenv("LOG_FILE")
    setup_logging(level=log_level, log_file=log_file)