"""
日志配置模块 - 使用loguru提供更简洁、功能更强大的日志记录功能
"""

import os
import sys
from loguru import logger
from pathlib import Path


def setup_logging(
    level: str = "INFO",
    log_file: str = "logs/app.log",
    rotation: str = "100 MB",
    retention: str = "30 days",
    compression: str = "zip",
    format: str = "{time:YYYY-MM-DD HH:mm:ss.SSS} | {level: <8} | {name}:{function}:{line} - {message}"
):
    """
    设置loguru日志配置
    
    Args:
        level: 日志级别 (DEBUG, INFO, WARNING, ERROR, CRITICAL)
        log_file: 日志文件路径
        rotation: 日志轮转策略 ("100 MB", "1 week", "10 days" 等)
        retention: 日志保留时间 ("30 days", "3 months" 等)
        compression: 日志压缩格式 ("zip", "gz" 等)
        format: 日志格式
    """
    # 移除默认的日志处理器
    logger.remove()
    
    # 添加控制台输出
    logger.add(
        sys.stdout,
        level=level,
        format=format,
        colorize=True  # 启用彩色输出
    )
    
    # 确保日志目录存在
    log_path = Path(log_file)
    log_path.parent.mkdir(parents=True, exist_ok=True)
    
    # 添加文件输出（带轮转和压缩）
    logger.add(
        log_file,
        level=level,
        format=format,
        rotation=rotation,
        retention=retention,
        compression=compression,
        enqueue=True  # 异步写入
    )
    
    return logger


def get_logger(name: str = None):
    """
    获取logger实例
    
    Args:
        name: logger名称（可选，loguru不需要名称来区分logger）
        
    Returns:
        logger实例
    """
    return logger


# 默认配置
if __name__ != "__main__":
    # 从环境变量获取日志级别，默认为INFO
    log_level = os.getenv("LOG_LEVEL", "INFO").upper()
    
    # 从环境变量获取日志文件路径，默认为logs/app.log
    log_file = os.getenv("LOG_FILE", "logs/app.log")
    
    # 初始化日志配置
    setup_logging(level=log_level, log_file=log_file)