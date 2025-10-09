"""
缓存工厂模块
根据配置创建相应的缓存实例
"""

from typing import Dict, Any
from .cache import CacheInterface
from .memory_cache import MemoryCache
from utils.logger import get_logger

logger = get_logger(__name__)


class CacheFactory:
    """缓存工厂类"""
    
    # 注册的缓存类型
    _cache_types = {
        'memory': MemoryCache
    }
    
    @classmethod
    def register_cache(cls, cache_type: str, cache_class):
        """注册新的缓存类型"""
        cls._cache_types[cache_type] = cache_class
        logger.info(f"注册缓存类型: {cache_type}")
    
    @classmethod
    def create_cache(cls, cache_config: Dict[str, Any]) -> CacheInterface:
        """
        根据配置创建缓存实例
        
        Args:
            cache_config: 缓存配置字典
                - type: 缓存类型
                - config: 缓存配置参数
                
        Returns:
            缓存实例
            
        Raises:
            ValueError: 当缓存类型不支持时
        """
        cache_type = cache_config.get('type', 'memory')
        config = cache_config.get('config', {})
        
        if cache_type not in cls._cache_types:
            raise ValueError(f"不支持的缓存类型: {cache_type}")
        
        cache_class = cls._cache_types[cache_type]
        
        try:
            # 处理参数映射
            if cache_type == 'memory' and 'expire_time' in config:
                # 将expire_time映射为default_ttl
                config['default_ttl'] = config.pop('expire_time')
            
            # 创建缓存实例
            cache_instance = cache_class(**config)
            logger.info(f"创建缓存实例: {cache_type}")
            return cache_instance
        except Exception as e:
            logger.error(f"创建缓存实例失败: {e}")
            raise
    
    @classmethod
    def get_available_cache_types(cls) -> list:
        """获取所有可用的缓存类型"""
        return list(cls._cache_types.keys())