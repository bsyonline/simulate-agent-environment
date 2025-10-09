"""
MongoDB存储实现
"""

import json
from typing import Dict, Any, Optional
from .storage import LocalStorage


try:
    from pymongo import MongoClient
    from pymongo.errors import PyMongoError
    MONGODB_AVAILABLE = True
except ImportError:
    MONGODB_AVAILABLE = False
    MongoClient = None
    PyMongoError = Exception


class MongoDBStorage(LocalStorage):
    """MongoDB存储实现类"""
    
    def __init__(self, connection_string: str, 
                 database_name: str, collection_name: str):
        """
        初始化MongoDB存储
        
        Args:
            connection_string: MongoDB连接字符串
            database_name: 数据库名称
            collection_name: 集合名称
        """
        if not MONGODB_AVAILABLE:
            raise ImportError("pymongo模块未安装，请先安装: pip install pymongo")
        
        self.connection_string = connection_string
        self.database_name = database_name
        self.collection_name = collection_name
        self.client = None
        self.db = None
        self.collection = None
        self._connect()
    
    def _connect(self):
        """建立数据库连接"""
        try:
            self.client = MongoClient(self.connection_string)
            self.db = self.client[self.database_name]
            self.collection = self.db[self.collection_name]
            
            # 创建索引以提高查询性能
            self.collection.create_index([("query", 1), ("engine", 1)], unique=True)
        except PyMongoError as e:
            raise Exception(f"连接MongoDB失败: {e}")
    
    def query(self, query: str, engine: Optional[str] = None) -> Dict[str, Any]:
        """
        查询数据
        
        Args:
            query: 查询字符串
            engine: 搜索引擎名称
            
        Returns:
            查询结果字典，如果不存在则返回空字典
        """
        try:
            # 构造查询条件
            filter_query = {"query": query}
            if engine:
                filter_query["engine"] = engine
                
            # 查询文档
            doc = self.collection.find_one(filter_query)
            
            if doc:
                return doc["result"]
            else:
                return {}
        except PyMongoError as e:
            print(f"查询数据时发生错误: {e}")
            return {}
    
    def save(self, query: str, engine: str, result: Dict[str, Any]) -> None:
        """
        保存数据
        
        Args:
            query: 查询字符串
            engine: 搜索引擎名称
            result: 要保存的结果字典
        """
        try:
            # 构造要保存的文档
            document = {
                "query": query,
                "engine": engine,
                "result": result
            }
            
            # 使用upsert操作，如果存在则更新，否则插入
            self.collection.replace_one(
                {"query": query, "engine": engine},
                document,
                upsert=True
            )
        except PyMongoError as e:
            print(f"保存数据时发生错误: {e}")
    
    def batch_save(self, results: list[Dict[str, Any]], engine: Optional[str] = None) -> None:
        """
        批量保存数据
        
        Args:
            results: 要保存的结果字典列表
            engine: 搜索引擎名称
        """
        try:
            documents = []
            for result in results:
                query = result.get('query', str(hash(str(result))))
                document = {
                    "query": query,
                    "engine": engine or result.get('engine', ''),
                    "result": result
                }
                documents.append(document)
            
            if documents:
                # 使用bulk_write进行批量操作
                from pymongo import ReplaceOne
                operations = [
                    ReplaceOne(
                        {"query": doc["query"], "engine": doc["engine"]},
                        doc,
                        upsert=True
                    ) for doc in documents
                ]
                self.collection.bulk_write(operations)
        except PyMongoError as e:
            print(f"批量保存数据时发生错误: {e}")
    
    def delete(self, query: str, engine: Optional[str] = None) -> bool:
        """
        删除数据
        
        Args:
            query: 查询字符串
            engine: 搜索引擎名称（可选）
            
        Returns:
            是否成功删除
        """
        try:
            # 构造删除条件
            filter_query = {"query": query}
            if engine:
                filter_query["engine"] = engine
                
            result = self.collection.delete_one(filter_query)
            return result.deleted_count > 0
        except PyMongoError as e:
            print(f"删除数据时发生错误: {e}")
            return False
    
    def close(self):
        """关闭数据库连接"""
        if hasattr(self, 'client') and self.client:
            self.client.close()
    
    def __del__(self):
        """析构函数，确保数据库连接被关闭"""
        self.close()