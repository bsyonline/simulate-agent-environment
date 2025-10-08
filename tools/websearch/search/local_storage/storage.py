"""
本地存储接口定义
"""

from abc import ABC, abstractmethod
from typing import Dict, Any, Optional


class LocalStorage(ABC):
    """本地存储抽象基类"""
    
    @abstractmethod
    def query(self, query: str, engine: str) -> Dict[str, Any]:
        """
        查询数据
        
        Args:
            query: 查询字符串
            engine: 搜索引擎名称
            
        Returns:
            查询结果字典
        """
        pass
    
    @abstractmethod
    def save(self, query: str, engine: str, result: Dict[str, Any]) -> None:
        """
        保存数据
        
        Args:
            query: 查询字符串
            engine: 搜索引擎名称
            result: 要保存的结果字典
        """
        pass