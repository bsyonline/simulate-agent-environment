from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from typing import Dict, Any, List, Optional
from search.websearch.adapter.search_adapter import SearchAdapterFactory, load_search_api_config, search_api_config
from config.config import config
from search.search import search, local_storage
from search.local_storage import StorageFactory
from cache.factory import CacheFactory
from utils.logger import get_logger

import httpx
import asyncio
import time
import hashlib
from dataclasses import dataclass
from datetime import datetime, timedelta

from model.base import ErrorResponse, SuccessResponse

# 模型定义
class SearchQueryRequest(BaseModel):
    """搜索查询请求模型"""
    query: str


class SearchQueryResponse(BaseModel):
    """搜索查询响应模型"""
    result: List[Dict[str, str]]
    code: int = 200
    message: str = "success"

router = APIRouter(prefix="/search", tags=["search"])

logger = get_logger("search_router")

# 全局缓存实例
try:
    search_cache = CacheFactory.create_cache(config.cache_config)
    logger.info(f"缓存实例初始化成功: {config.cache_config.get('type', 'unknown')}")
except Exception as e:
    logger.error(f"缓存实例初始化失败: {e}")
    # 创建默认的内存缓存作为备选
    from cache.memory_cache import MemoryCache
    search_cache = MemoryCache()
    logger.info("使用默认内存缓存作为备选")





@router.post("/query_new", response_model=SearchQueryResponse)
async def search_new(request: SearchQueryRequest) -> Dict[str, Any]:
    """
    新的搜索查询接口，使用统一的搜索逻辑
    
    查询流程：
    1. 检查缓存中是否有结果
    2. 如果缓存命中，直接返回缓存结果
    3. 如果缓存未命中，执行search.query进行搜索
    4. 将搜索结果缓存并返回
    
    Args:
        request: 包含查询字符串的请求体
        
    Returns:
        统一格式的搜索结果
    """
    try:
        # 记录请求日志
        logger.info(f"收到新的搜索请求: query={request.query}")
        
        # 检查缓存
        cached_result = search_cache.get(request.query)
        logger.info(f"==================cached_result={cached_result}")
        if cached_result and cached_result['result'] != []:
            logger.info(f"缓存命中，直接返回结果: query={request.query}")
            return cached_result
        
        logger.info(f"缓存未命中，执行search.query进行搜索: query={request.query}")
        
        # 调用search.query进行搜索
        search_result = await search.query(request.query)
        logger.info(f"=======search_result={search_result}")

        if 'error' in search_result and search_result['error']:
            raise HTTPException(status_code=500, detail=search_result['error'])

        # 缓存搜索结果
        search_cache.set(request.query, search_result)
        logger.info(f"搜索结果已缓存: query={request.query}")

        return search_result
        
    except HTTPException:
        # 直接重新抛出HTTPException，由全局异常处理器处理
        raise
    except Exception as e:
        logger.error(f"新的搜索请求处理失败: {str(e)}")
        # 抛出HTTPException，由全局异常处理器处理
        raise HTTPException(status_code=500, detail="搜索请求处理失败")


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
        engine = None
        for engine_name, config in search_api_config.items():
            if config.get('default', False):
                engine = engine_name
                break
        
        # 如果没有找到默认搜索引擎，使用baidu作为备选
        if not engine:
            engine = 'baidu'
            logger.warning("未在配置中找到默认搜索引擎，使用baidu作为备选")
        
        # 检查缓存
        cached_result = search_cache.get(request.query, engine)
        if cached_result and cached_result['result'] != []:
            logger.info(f"缓存命中，直接返回结果: query={request.query}, engine={engine}")
            return cached_result
        
        logger.info(f"缓存未命中，执行搜索: query={request.query}, engine={engine}")
        
        # 记录查询到本地存储（如果已初始化）
        if local_storage:
            response_data = local_storage.query(request.query, engine)

        if not response_data:


            # 获取默认搜索引擎的适配器
            try:
                adapter = SearchAdapterFactory.get_adapter(engine)
                logger.info(f"使用搜索引擎: {engine}")
            except ValueError as e:
                logger.error(f"不支持的搜索引擎: {engine}")
                raise HTTPException(status_code=400, detail=str(e))
            
            # 获取API URL
            api_url = adapter.get_api_url()
            if not api_url:
                logger.error(f"搜索引擎{engine}的API URL未配置")
                # 抛出HTTPException，由全局异常处理器处理
                raise HTTPException(status_code=500, detail=f"搜索引擎{engine}配置不完整")
            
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
                # 将认证错误传递给搜索服务的错误处理机制
                if e.response.status_code == 401:
                    # 重新抛出认证错误，让搜索服务处理
                    raise Exception(f"认证失败: {e.response.reason_phrase}")
                else:
                    # 抛出HTTPException，由全局异常处理器处理
                    raise HTTPException(status_code=e.response.status_code, detail=f"搜索API请求失败: {e.response.reason_phrase}")
            except httpx.RequestError as e:
                logger.error(f"搜索API请求失败: 网络错误 {e}")
                # 抛出HTTPException，由全局异常处理器处理
                raise HTTPException(status_code=503, detail="搜索服务暂时不可用")
            except asyncio.TimeoutError:
                logger.error(f"搜索API请求超时")
                # 抛出HTTPException，由全局异常处理器处理
                raise HTTPException(status_code=504, detail="搜索请求超时")
        
            # 保存结果到本地存储（如果已初始化）
            if local_storage:
                local_storage.save(request.query, engine, response_data)

        # 解析响应格式
        logger.debug(f"开始解析响应数据: {response_data}")
        result = adapter.parse_response(response_data)
        logger.debug(f"解析后的搜索结果: {result}")

        # 缓存搜索结果
        search_cache.set(request.query, engine, result)
        logger.info(f"搜索结果已缓存: query={request.query}, engine={engine}")

        return result
        
    except HTTPException:
        # 直接重新抛出HTTPException，不需要额外处理
        raise
    except Exception as e:
        logger.error(f"搜索适配器请求失败: {str(e)}")
        # 抛出HTTPException，由全局异常处理器处理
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
        return {"engines": []}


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
        return {
            "cache_size": 0,
            "default_ttl": 0,
            "hits": 0,
            "misses": 0,
            "total_requests": 0,
            "hit_rate": 0.0
        }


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
        return {"message": "清空缓存失败"}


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
        return {"message": "缓存失效操作失败"}


@router.get("/status")
async def get_search_status() -> Dict[str, Any]:
    """
    获取搜索服务状态信息（包括熔断器和降级策略状态）
    
    响应格式：
    {
        "circuit_breaker": {
            "state": "closed/open/half_open",
            "failure_count": 失败次数,
            "last_failure_time": 最后失败时间,
            "half_open_attempts": 半开状态尝试次数
        },
        "fallback_strategy": {
            "current_level": "primary/secondary/cache_only/error",
            "available_engines": [可用搜索引擎列表],
            "current_engine": 当前使用的搜索引擎,
            "fallback_history": [降级历史记录]
        }
    }
    
    Returns:
        搜索服务状态信息
    """
    try:
        # 获取搜索服务的状态信息
        status = search.get_status()
        return status
        
    except Exception as e:
        logger.error(f"获取搜索服务状态失败: {e}")
        return {
            "circuit_breaker": {
                "state": "error",
                "failure_count": 0,
                "last_failure_time": None,
                "half_open_attempts": 0
            },
            "fallback_strategy": {
                "current_level": "error",
                "available_engines": [],
                "current_engine": None,
                "fallback_history": []
            }
        }

