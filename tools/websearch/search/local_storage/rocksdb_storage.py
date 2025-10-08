"""
RocksDB存储实现
"""

import json
import os
from typing import Dict, Any, Optional

from .storage import LocalStorage


try:
    import rocksdb
    ROCKSDB_AVAILABLE = True
except ImportError:
    ROCKSDB_AVAILABLE = False
    rocksdb = None


class RocksDBStorage(LocalStorage):
    """RocksDB存储实现类"""
    
    def __init__(self, db_path: str = "local_storage.db"):
        """
        初始化RocksDB存储
        
        Args:
            db_path: 数据库文件路径
        """
        if not ROCKSDB_AVAILABLE:
            raise ImportError("rocksdb模块未安装，请先安装: pip install python-rocksdb")
        
        self.db_path = db_path
        self.db = None
        self._open_db()
    
    def _open_db(self):
        """打开数据库连接"""
        # 确保目录存在
        os.makedirs(os.path.dirname(self.db_path) if os.path.dirname(self.db_path) else ".", exist_ok=True)
        
        # 配置RocksDB选项
        opts = rocksdb.Options()
        opts.create_if_missing = True
        opts.max_open_files = 300000
        opts.write_buffer_size = 67108864
        opts.max_write_buffer_number = 3
        opts.target_file_size_base = 67108864
        
        # 打开数据库
        self.db = rocksdb.DB(self.db_path, opts)
    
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
            # 使用查询字符串和引擎作为key
            if engine:
                key = f"{engine}:{query}".encode('utf-8')
            else:
                key = query.encode('utf-8')
                
            value = self.db.get(key)
            
            if value:
                return json.loads(value.decode('utf-8'))
            else:
                return {}
        except Exception as e:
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
            # 使用查询字符串和引擎作为key
            if engine:
                key = f"{engine}:{query}".encode('utf-8')
            else:
                key = query.encode('utf-8')
                
            value = json.dumps(result, ensure_ascii=False).encode('utf-8')
            
            # 保存到数据库
            self.db.put(key, value)
        except Exception as e:
            print(f"保存数据时发生错误: {e}")
    
    def batch_save(self, results: list[Dict[str, Any]], engine: Optional[str] = None) -> None:
        """
        批量保存数据
        
        Args:
            results: 要保存的结果字典列表
            engine: 搜索引擎名称
        """
        try:
            batch = rocksdb.WriteBatch()
            
            for result in results:
                query = result.get('query', str(hash(str(result))))
                if engine:
                    key = f"{engine}:{query}".encode('utf-8')
                else:
                    key = query.encode('utf-8')
                    
                value = json.dumps(result, ensure_ascii=False).encode('utf-8')
                batch.put(key, value)
            
            self.db.write(batch)
        except Exception as e:
            print(f"批量保存数据时发生错误: {e}")
    
    def delete(self, query: str) -> bool:
        """
        删除数据
        
        Args:
            query: 查询字符串
            
        Returns:
            是否成功删除
        """
        try:
            key = query.encode('utf-8')
            self.db.delete(key)
            return True
        except Exception as e:
            print(f"删除数据时发生错误: {e}")
            return False
    
    def close(self):
        """关闭数据库连接"""
        if self.db:
            self.db.close()
    
    def __del__(self):
        """析构函数，确保数据库连接被关闭"""
        self.close()