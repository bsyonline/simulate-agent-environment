"""
缓存接口定义
"""

from abc import ABC, abstractmethod
from typing import Dict, Any, Optional


class CacheInterface(ABC):
    """缓存接口抽象基类"""
    
    @abstractmethod
    def get(self, query: str) -> Optional[Dict[str, Any]]:
        """
        从缓存中获取数据
        
        Args:
            query: 查询字符串
            
        Returns:
            缓存数据，如果不存在则返回None
        """
        pass
    
    @abstractmethod
    def set(self, query: str, data: Dict[str, Any], ttl: Optional[int] = None) -> None:
        """
        设置缓存数据
        
        Args:
            query: 查询字符串
            data: 要缓存的数据
            ttl: 缓存生存时间（秒）
        """
        pass
    
    @abstractmethod
    def invalidate(self, query: str) -> None:
        """
        使特定查询的缓存失效
        
        Args:
            query: 查询字符串
        """
        pass
    
    @abstractmethod
    def clear(self) -> None:
        """清空所有缓存"""
        pass
    
    @abstractmethod
    def cleanup_expired(self) -> None:
        """清理过期缓存"""
        pass
    
    @abstractmethod
    def get_stats(self) -> Dict[str, Any]:
        """获取缓存统计信息"""
        pass