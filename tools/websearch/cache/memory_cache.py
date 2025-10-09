"""
内存缓存实现
"""

import time
import hashlib
from typing import Dict, Any, Optional
from dataclasses import dataclass
from .cache import CacheInterface
from utils.logger import get_logger

logger = get_logger(__name__)


@dataclass
class CacheEntry:
    """缓存条目"""
    data: Dict[str, Any]
    created_at: float
    expires_at: float


class MemoryCache(CacheInterface):
    """内存缓存实现类"""
    
    def __init__(self, default_ttl: int = 300):  # 默认5分钟
        """
        初始化内存缓存
        
        Args:
            default_ttl: 默认缓存生存时间（秒）
        """
        self._cache: Dict[str, CacheEntry] = {}
        self.default_ttl = default_ttl
        self._hits = 0  # 缓存命中次数
        self._misses = 0  # 缓存未命中次数
        logger.info(f"内存缓存初始化成功，默认TTL: {default_ttl}秒")
    
    def _generate_key(self, query: str) -> str:
        """生成缓存键"""
        key_string = f"{query}"
        return hashlib.md5(key_string.encode()).hexdigest()
    
    def get(self, query: str) -> Optional[Dict[str, Any]]:
        """从缓存中获取数据"""
        key = self._generate_key(query)
        
        if key in self._cache:
            entry = self._cache[key]
            
            # 检查是否过期
            if time.time() < entry.expires_at:
                self._hits += 1
                logger.debug(f"缓存命中: query={query}")
                return entry.data
            else:
                # 过期数据，删除
                del self._cache[key]
                logger.debug(f"缓存过期: query={query}")
        
        self._misses += 1
        return None
    
    def set(self, query: str, data: Dict[str, Any], ttl: Optional[int] = None) -> None:
        """设置缓存数据"""
        key = self._generate_key(query)
        ttl = ttl or self.default_ttl
        
        entry = CacheEntry(
            data=data,
            created_at=time.time(),
            expires_at=time.time() + ttl
        )
        
        self._cache[key] = entry
        logger.debug(f"缓存设置: query={query}, ttl={ttl}")
    
    def invalidate(self, query: str) -> None:
        """使特定查询的缓存失效"""
        key = self._generate_key(query)
        if key in self._cache:
            del self._cache[key]
            logger.debug(f"缓存失效: query={query}")
    
    def clear(self) -> None:
        """清空所有缓存"""
        self._cache.clear()
        logger.info("缓存已清空")
    
    def cleanup_expired(self) -> None:
        """清理过期缓存"""
        current_time = time.time()
        expired_keys = [
            key for key, entry in self._cache.items()
            if current_time >= entry.expires_at
        ]
        
        for key in expired_keys:
            del self._cache[key]
        
        if expired_keys:
            logger.debug(f"清理了 {len(expired_keys)} 个过期缓存条目")
    
    def get_stats(self) -> Dict[str, Any]:
        """获取缓存统计信息"""
        total_requests = self._hits + self._misses
        hit_rate = self._hits / total_requests if total_requests > 0 else 0
        
        return {
            "hits": self._hits,
            "misses": self._misses,
            "total_requests": total_requests,
            "hit_rate": round(hit_rate * 100, 2),  # 百分比格式
            "cache_size": len(self._cache),
            "default_ttl": self.default_ttl
        }