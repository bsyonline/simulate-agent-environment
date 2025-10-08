"""
本地存储模块
提供本地查询和存储接口
"""

from .storage import LocalStorage
from .factory import StorageFactory

__all__ = ["LocalStorage", "StorageFactory"]