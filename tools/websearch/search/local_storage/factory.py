"""
存储工厂模块
根据配置创建相应的存储实例
"""

from typing import Dict, Any
from .storage import LocalStorage
from .rocksdb_storage import RocksDBStorage
from .mock_storage import MockStorage
from .mongodb_storage import MongoDBStorage
from logger import get_logger

logger = get_logger(__name__)


class StorageFactory:
    """存储工厂类"""
    
    # 注册的存储类型
    _storage_types = {
        'rocksdb': RocksDBStorage,
        'mock': MockStorage,
        'mongodb': MongoDBStorage
    }
    
    @classmethod
    def register_storage(cls, storage_type: str, storage_class):
        """注册新的存储类型"""
        cls._storage_types[storage_type] = storage_class
        logger.info(f"注册存储类型: {storage_type}")
    
    @classmethod
    def create_storage(cls, storage_config: Dict[str, Any]) -> LocalStorage:
        """
        根据配置创建存储实例
        
        Args:
            storage_config: 存储配置字典
                - type: 存储类型
                - config: 存储配置参数
                
        Returns:
            存储实例
            
        Raises:
            ValueError: 当存储类型不支持时
        """
        storage_type = storage_config.get('type', 'rocksdb')
        config = storage_config.get('config', {})
        
        if storage_type not in cls._storage_types:
            raise ValueError(f"不支持的存储类型: {storage_type}")
        
        storage_class = cls._storage_types[storage_type]
        
        try:
            # 创建存储实例
            storage_instance = storage_class(**config)
            logger.info(f"创建存储实例: {storage_type}")
            return storage_instance
        except Exception as e:
            logger.error(f"创建存储实例失败: {e}")
            raise
    
    @classmethod
    def get_available_storage_types(cls) -> list:
        """获取所有可用的存储类型"""
        return list(cls._storage_types.keys())