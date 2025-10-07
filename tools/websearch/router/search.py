from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Dict, Any, List, Optional
from adapter.search_adapter import SearchAdapterFactory, load_search_api_config, search_api_config
import logging
import httpx
import asyncio
import time
import hashlib
from dataclasses import dataclass
from datetime import datetime, timedelta

from model.base import ErrorResponse, SuccessResponse

router = APIRouter(prefix="/search", tags=["search"])

logger = logging.getLogger("search_router")


@dataclass
class CacheEntry:
    """缓存条目"""
    data: Dict[str, Any]
    created_at: float
    expires_at: float


class SearchCache:
    """搜索缓存管理器"""
    
    def __init__(self, default_ttl: int = 300):  # 默认5分钟
        self._cache: Dict[str, CacheEntry] = {}
        self.default_ttl = default_ttl
        self._hits = 0  # 缓存命中次数
        self._misses = 0  # 缓存未命中次数
    
    def _generate_key(self, query: str, engine: str) -> str:
        """生成缓存键"""
        key_string = f"{engine}:{query}"
        return hashlib.md5(key_string.encode()).hexdigest()
    
    def get(self, query: str, engine: str) -> Optional[Dict[str, Any]]:
        """从缓存中获取数据"""
        key = self._generate_key(query, engine)
        
        if key in self._cache:
            entry = self._cache[key]
            
            # 检查是否过期
            if time.time() < entry.expires_at:
                self._hits += 1
                logger.debug(f"缓存命中: query={query}, engine={engine}")
                return entry.data
            else:
                # 过期数据，删除
                del self._cache[key]
                logger.debug(f"缓存过期: query={query}, engine={engine}")
        
        self._misses += 1
        return None
    
    def set(self, query: str, engine: str, data: Dict[str, Any], ttl: Optional[int] = None) -> None:
        """设置缓存数据"""
        key = self._generate_key(query, engine)
        ttl = ttl or self.default_ttl
        
        entry = CacheEntry(
            data=data,
            created_at=time.time(),
            expires_at=time.time() + ttl
        )
        
        self._cache[key] = entry
        logger.debug(f"缓存设置: query={query}, engine={engine}, ttl={ttl}")
    
    def invalidate(self, query: str, engine: str) -> None:
        """使特定查询的缓存失效"""
        key = self._generate_key(query, engine)
        if key in self._cache:
            del self._cache[key]
            logger.debug(f"缓存失效: query={query}, engine={engine}")
    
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


# 全局缓存实例
search_cache = SearchCache()


class SearchQueryRequest(BaseModel):
    """\搜索查询请求模型"""
    query: str


class SearchQueryResponse(BaseModel):
    """\搜索查询响应模型"""
    result: List[Dict[str, str]]


@router.post("/test", response_model=SearchQueryResponse)
async def test(request: SearchQueryRequest) -> Dict[str, Any]:
    return {"result": [{"content": request.query}]}


@router.post("/query", response_model=SearchQueryResponse)
async def search_with_adapter(request: SearchQueryRequest) -> Dict[str, Any]:
    """
    使用搜索适配器的统一搜索接口（带缓存）
    
    请求格式：
    {
        "query": "搜索查询字符串"
    }
    
    响应格式：
    {
        "result": [
            {"content": "搜索结果内容"}
        ]
    }
    
    Args:
        request: 包含查询字符串的请求体
        
    Returns:
        统一格式的搜索结果
        
    Raises:
        HTTPException: 当搜索请求失败时
    """
    try:
        # 记录请求日志
        logger.info(f"收到搜索适配器请求: query={request.query}")
        
        # 确保搜索API配置已加载
        if not search_api_config:
            load_search_api_config()
        
        # 从配置中获取默认搜索引擎
        default_engine = None
        for engine_name, config in search_api_config.items():
            if config.get('default', False):
                default_engine = engine_name
                break
        
        # 如果没有找到默认搜索引擎，使用baidu作为备选
        if not default_engine:
            default_engine = 'baidu'
            logger.warning("未在配置中找到默认搜索引擎，使用baidu作为备选")
        
        # 检查缓存
        cached_result = search_cache.get(request.query, default_engine)
        if cached_result:
            logger.info(f"缓存命中，直接返回结果: query={request.query}, engine={default_engine}")
            return cached_result
        
        logger.info(f"缓存未命中，执行搜索: query={request.query}, engine={default_engine}")
        
        # 获取默认搜索引擎的适配器
        try:
            adapter = SearchAdapterFactory.get_adapter(default_engine)
            logger.info(f"使用搜索引擎: {default_engine}")
        except ValueError as e:
            logger.error(f"不支持的搜索引擎: {default_engine}")
            raise HTTPException(status_code=400, detail=str(e))
        
        # 获取API URL
        api_url = adapter.get_api_url()
        if not api_url:
            logger.error(f"搜索引擎{default_engine}的API URL未配置")
            raise HTTPException(status_code=500, detail=f"搜索引擎{default_engine}配置不完整")
        
        # 准备API请求格式
        api_request = adapter.prepare_request(request.query)
        logger.debug(f"准备的API请求: {api_request}")
        
        # 调用实际的搜索API
        try:
            timeout = httpx.Timeout(10.0)
            async with httpx.AsyncClient(timeout=timeout) as client:
                # 使用适配器准备请求头
                headers = adapter.prepare_headers()
                
                # 根据API配置选择请求方法
                method = adapter.config.get('method', 'POST').upper()
                logger.debug(f"准备发送请求到 {api_url}, 方法: {method}, headers: {headers}")
                
                if method == 'GET':
                    response = await client.get(api_url, params=api_request, headers=headers)
                else:
                    response = await client.post(api_url, json=api_request, headers=headers)
                
                # 检查响应状态
                response.raise_for_status()
                logger.debug(f"API响应状态: {response.status_code}")
                response_data = response.json()
                
        except httpx.HTTPStatusError as e:
            logger.error(f"搜索API请求失败: HTTP错误 {e.response.status_code}: {e.response.text}")
            raise HTTPException(status_code=e.response.status_code, detail=f"搜索API请求失败: {e.response.reason_phrase}")
        except httpx.RequestError as e:
            logger.error(f"搜索API请求失败: 网络错误 {e}")
            raise HTTPException(status_code=503, detail="搜索服务暂时不可用")
        except asyncio.TimeoutError:
            logger.error(f"搜索API请求超时")
            raise HTTPException(status_code=504, detail="搜索请求超时")
        
        # 解析响应格式
        logger.debug(f"开始解析响应数据: {response_data}")
        result = adapter.parse_response(response_data)
        logger.debug(f"解析后的搜索结果: {result}")

        # 缓存搜索结果
        search_cache.set(request.query, default_engine, result)
        logger.info(f"搜索结果已缓存: query={request.query}, engine={default_engine}")

        return result
        
    except HTTPException:
        # 直接重新抛出HTTPException，不需要额外处理
        raise
    except Exception as e:
        logger.error(f"搜索适配器请求失败: {str(e)}")
        raise HTTPException(status_code=500, detail="搜索请求处理失败")


@router.get("/engines")
async def list_search_engines() -> Dict[str, List[Dict[str, Any]]]:
    """
    获取所有可用的搜索引擎列表
    
    响应格式：
    {
        "engines": [
            {
                "name": "搜索引擎名称",
                "is_active": true/false,
                "description": "搜索引擎描述"
            }
        ]
    }
    
    Returns:
        包含所有可用搜索引擎信息的列表
    """
    try:
        # 确保搜索API配置已加载
        if not search_api_config:
            load_search_api_config()
        
        engines = []
        for engine_name, config in search_api_config.items():
            engines.append({
                "name": engine_name,
                "is_active": config.get('is_active', True),
                "description": config.get('description', '')
            })
        
        return {"engines": engines}
        
    except Exception as e:
        logger.error(f"获取搜索引擎列表失败: {e}")
        raise HTTPException(status_code=500, detail="获取搜索引擎列表失败")


@router.get("/cache/status")
async def get_cache_status() -> Dict[str, Any]:
    """
    获取缓存状态信息
    
    响应格式：
    {
        "cache_size": 缓存条目数量,
        "default_ttl": 默认缓存时间（秒）,
        "hits": 缓存命中次数,
        "misses": 缓存未命中次数,
        "total_requests": 总请求次数,
        "hit_rate": 缓存命中率（百分比）
    }
    
    Returns:
        缓存状态信息
    """
    try:
        # 清理过期缓存
        search_cache.cleanup_expired()
        
        # 获取完整的统计信息
        stats = search_cache.get_stats()
        
        return stats
        
    except Exception as e:
        logger.error(f"获取缓存状态失败: {e}")
        raise HTTPException(status_code=500, detail="获取缓存状态失败")


@router.delete("/cache/clear")
async def clear_cache() -> Dict[str, str]:
    """
    清空所有缓存
    
    响应格式：
    {
        "message": "缓存已清空"
    }
    
    Returns:
        操作结果
    """
    try:
        search_cache.clear()
        return {"message": "缓存已清空"}
        
    except Exception as e:
        logger.error(f"清空缓存失败: {e}")
        raise HTTPException(status_code=500, detail="清空缓存失败")


@router.delete("/cache/invalidate")
async def invalidate_cache(query: str, engine: str) -> Dict[str, str]:
    """
    使特定查询的缓存失效
    
    参数:
        query: 搜索查询字符串
        engine: 搜索引擎名称
    
    响应格式：
    {
        "message": "缓存已失效"
    }
    
    Returns:
        操作结果
    """
    try:
        search_cache.invalidate(query, engine)
        return {"message": f"查询 '{query}' 在引擎 '{engine}' 的缓存已失效"}
        
    except Exception as e:
        logger.error(f"缓存失效操作失败: {e}")
        raise HTTPException(status_code=500, detail="缓存失效操作失败")


@router.get("/")
async def search(query: str = None, service: str = None):
    """通用搜索接口"""
    try:
        # 如果提供了查询参数
        if query:
            # 根据服务参数决定如何处理查询
            if service:
                # 如果指定了特定服务
                target_service_url = ""
                if not target_service_url:
                    return ErrorResponse(
                        code=404,
                        message=f"未找到服务: {service}",
                        data={"query": query, "service": service}
                    )
                
                # 返回模拟的搜索结果
                search_data = {
                    "query": query,
                    "service": service,
                    "result": f"在{service}中搜索'{query}'的结果",
                    "data": [
                        {"id": 1, "title": f"结果1: {query}", "description": "这是搜索结果的描述"},
                        {"id": 2, "title": f"结果2: {query}", "description": "这是另一个搜索结果的描述"}
                    ]
                }
                return SuccessResponse(
                    data=search_data
                )
            else:
                # 如果没有指定特定服务，执行全局搜索
                services = ""
                results = []
                
                # 模拟在所有服务中搜索
                for svc_name in services.keys():
                    results.append({
                        "service": svc_name,
                        "data": [
                            {"id": 1, "title": f"{svc_name}结果1: {query}", "description": f"在{svc_name}中找到的相关内容"},
                            {"id": 2, "title": f"{svc_name}结果2: {query}", "description": f"在{svc_name}中找到的更多内容"}
                        ]
                    })
                
                search_data = {
                    "query": query,
                    "results": results
                }
                return SuccessResponse(
                    data=search_data
                )
        else:
            # 如果没有提供查询参数，返回错误
            return ErrorResponse(
                code=400,
                message="查询参数'query'是必需的"
            )
    except Exception as e:
        # 处理异常
        return ErrorResponse(
            code=500,
            message="搜索过程中发生错误",
            error=str(e),
            data={"query": query}
        )