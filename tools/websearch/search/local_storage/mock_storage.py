from typing import Dict, Any
import logging

logger = logging.getLogger(__name__)

from .storage import LocalStorage


class MockStorage(LocalStorage):
    """模拟存储实现类"""
    
    def __init__(self, db_path: str = "local_storage.db"):
        """
        初始化模拟存储
        
        Args:
            db_path: 数据库文件路径
        """
    
    def query(self, query: str, engine: str) -> Dict[str, Any]:
        """
        查询数据
        
        Args:
            query: 查询字符串
            engine: 搜索引擎名称
            
        Returns:
            查询结果字典，如果不存在则返回空字典
        """
        logger.info(f"本地Mock查询: {query}")
        return {}
    
    def save(self, query: str, engine: str, result: Dict[str, Any]) -> None:
        """
        保存数据
        
        Args:
            query: 查询字符串
            engine: 搜索引擎名称
            result: 要保存的结果字典
        """
        
        logger.info(f"本地Mock保存: {result}")
    