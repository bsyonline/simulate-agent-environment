"""
日志配置模块 - 提供统一的日志格式和工具
"""

import logging
import sys
from datetime import datetime
from typing import Optional
import colorama
from colorama import Fore, Back, Style

# 初始化colorama（Windows自动处理ANSI转义序列）
colorama.init(autoreset=True)


class ColoredFormatter(logging.Formatter):
    """带颜色的日志格式化器"""

    # 颜色映射
    COLORS = {
        'DEBUG': Fore.CYAN,
        'INFO': Fore.GREEN,
        'WARNING': Fore.YELLOW,
        'ERROR': Fore.RED,
        'CRITICAL': Fore.MAGENTA + Style.BRIGHT,
    }

    def format(self, record):
        # 保存原始级别名称
        log_color = self.COLORS.get(record.levelname, '')

        # 格式化时间
        log_time = datetime.fromtimestamp(record.created).strftime('%Y-%m-%d %H:%M:%S.%f')[:-3]

        # 构建格式化的消息
        if record.levelno >= logging.ERROR:
            # 错误级别以上显示详细信息
            message = f"{log_color}{Style.BRIGHT}[{record.levelname}]{Style.RESET_ALL}"
            message += f" {Fore.WHITE}{log_time}{Style.RESET_ALL}"
            message += f" {Fore.BLUE}{record.name}{Style.RESET_ALL}"
            message += f" {Fore.WHITE}|{Style.RESET_ALL}"
            message += f" {log_color}{record.getMessage()}{Style.RESET_ALL}"

            if record.exc_info:
                # 添加异常信息
                message += f"\n{Fore.RED}{self.formatException(record.exc_info)}{Style.RESET_ALL}"
        else:
            # 普通级别使用简洁格式
            message = f"{log_color}[{record.levelname}]{Style.RESET_ALL}"
            message += f" {Fore.WHITE}{log_time}{Style.RESET_ALL}"
            message += f" {Fore.BLUE}{record.name.split('.')[-1]}{Style.RESET_ALL}"
            message += f" {Fore.WHITE}|{Style.RESET_ALL}"
            message += f" {record.getMessage()}"

        return message


class StructuredFormatter(logging.Formatter):
    """结构化日志格式化器（用于文件日志）"""

    def format(self, record):
        # 格式化时间
        log_time = datetime.fromtimestamp(record.created).strftime('%Y-%m-%d %H:%M:%S.%f')[:-3]

        # 构建JSON格式的结构化日志
        import json
        log_data = {
            'timestamp': log_time,
            'level': record.levelname,
            'logger': record.name,
            'message': record.getMessage(),
            'module': record.module,
            'function': record.funcName,
            'line': record.lineno
        }

        if record.exc_info:
            log_data['exception'] = self.formatException(record.exc_info)

        return json.dumps(log_data, ensure_ascii=False)


def setup_logging(
        level: str = "INFO",
        console_level: Optional[str] = None,
        file_level: Optional[str] = None,
        log_file: Optional[str] = None,
        use_colors: bool = True,
        structured_file: bool = True
) -> None:
    """
    设置日志配置

    Args:
        level: 默认日志级别
        console_level: 控制台日志级别（默认与level相同）
        file_level: 文件日志级别（默认与level相同）
        log_file: 日志文件路径
        use_colors: 是否在控制台使用颜色
        structured_file: 是否使用结构化格式记录文件日志
    """
    if console_level is None:
        console_level = level
    if file_level is None:
        file_level = level

    # 获取根logger
    root_logger = logging.getLogger()
    root_logger.setLevel(getattr(logging, level.upper()))

    # 清除现有的handler
    for handler in root_logger.handlers[:]:
        root_logger.removeHandler(handler)

    # 控制台handler
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(getattr(logging, console_level.upper()))

    if use_colors:
        console_formatter = ColoredFormatter()
    else:
        console_formatter = logging.Formatter(
            '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        )

    console_handler.setFormatter(console_formatter)
    root_logger.addHandler(console_handler)

    # 文件handler（如果指定了日志文件）
    if log_file:
        try:
            file_handler = logging.FileHandler(log_file, encoding='utf-8')
            file_handler.setLevel(getattr(logging, file_level.upper()))

            if structured_file:
                file_formatter = StructuredFormatter()
            else:
                file_formatter = logging.Formatter(
                    '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
                )

            file_handler.setFormatter(file_formatter)
            root_logger.addHandler(file_handler)
        except Exception as e:
            root_logger.warning(f"无法创建日志文件 {log_file}: {e}")


def get_logger(name: str) -> logging.Logger:
    """获取指定名称的logger实例"""
    return logging.getLogger(name)


def log_request_start(logger: logging.Logger, request_id: str, method: str, path: str, **kwargs):
    """记录请求开始"""
    logger.info(f"🚀 请求开始 | {method} {path}", extra={
        'request_id': request_id,
        'method': method,
        'path': path,
        'type': 'request_start',
        **kwargs
    })


def log_request_end(logger: logging.Logger, request_id: str, status_code: int, duration: float, **kwargs):
    """记录请求结束"""
    status_emoji = "✅" if status_code < 400 else "❌"
    logger.info(f"{status_emoji} 请求结束 | {status_code} | 耗时: {duration:.3f}s", extra={
        'request_id': request_id,
        'status_code': status_code,
        'duration': duration,
        'type': 'request_end',
        **kwargs
    })


def log_websocket_event(logger: logging.Logger, event_type: str, client_id: str, message: str = "", **kwargs):
    """记录WebSocket事件"""
    logger.info(f"WebSocket {event_type} | 客户端: {client_id} | {message}", extra={
        'event_type': event_type,
        'client_id': client_id,
        'log_message': message,  # 使用不同的key避免冲突
        'type': 'websocket_event',
        **kwargs
    })


# 默认配置
if __name__ != "__main__":
    # 模块被导入时自动配置基础日志
    setup_logging(level="INFO", use_colors=True)