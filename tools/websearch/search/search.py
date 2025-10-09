from abc import ABC, abstractmethod
from typing import List, Dict, Any, Optional
import os
import json
import time
from search.websearch.adapter.search_adapter import SearchAdapterFactory, get_search_api_config
from config.config import config
from search.local_storage import StorageFactory
from search.circuit_breaker import CircuitBreaker, CircuitBreakerOpenError
from search.fallback_strategy import FallbackStrategy, RetryStrategy
from utils.logger import get_logger
import httpx
import asyncio

logger = get_logger("search")


def load_search_api_config():
    """
    从配置文件加载搜索API配置

    Returns:
        搜索API配置字典
    """
    try:
        config_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                                   'config', 'config.json')
        with open(config_path, 'r') as f:
            data = json.load(f)
            return data.get('search_apis', {})
    except Exception as e:
        print(f"加载搜索API配置失败: {e}")
        # 返回默认配置
        return {
            
        }


class Search(ABC):
    """查询抽象基类"""

    @abstractmethod
    def query(self, query: str) -> Dict[str, Any]:
        """
        查询数据

        Args:
            query: 查询字符串

        Returns:
            查询结果字典
        """
        pass

# 全局存储实例
try:
    local_storage = StorageFactory.create_storage(config.storage_config)
    logger.info(f"存储实例初始化成功: {config.storage_config.get('type', 'unknown')}")
except Exception as e:
    logger.error(f"存储实例初始化失败: {e}")
    local_storage = None

def local_query(query: str, engine: str) -> Optional[Dict[str, List[Dict[str, str]]]]:
    """
        从本地存储查询数据

        Args:
            query: 查询字符串
            engine: 搜索引擎名称

        Returns:
            查询结果字典或None
    """
    logger.info(f"执行本地存储查询: query={query}, engine={engine}")
    return local_storage.query(query, engine)

def save_search_result(query: str, engine: str, result: Dict[str, List[Dict[str, str]]]):
    """
        保存搜索结果到本地存储

        Args:
            query: 查询字符串
            engine: 搜索引擎名称
            result: 要保存的结果字典
    """
    logger.info(f"保存搜索结果到本地存储: query={query}, engine={engine}")
    local_storage.save(query, engine, result)


class CommonSearch(Search):
    """通用查询实现"""
    
    def __init__(self):
        """初始化搜索实例"""
        # 获取搜索API配置
        search_api_config = get_search_api_config()
        
        # 初始化熔断器
        self.circuit_breaker = CircuitBreaker(
            failure_threshold=3,  # 3次失败后熔断
            recovery_timeout=30,  # 30秒后尝试恢复
            half_open_max_attempts=2  # 半开状态最多尝试2次
        )
        
        # 初始化降级策略
        available_engines = list(search_api_config.keys())
        self.fallback_strategy = FallbackStrategy(available_engines)
        
        # 初始化重试策略
        self.retry_strategy = RetryStrategy(max_retries=2, base_delay=1.0)
        
        logger.info(f"搜索实例初始化完成，可用搜索引擎: {available_engines}")

    async def query(self, query: str) -> Dict[str, Any]:
        """
            通用的查询逻辑

            Args:
                query: 查询字符串

            Returns:
                查询结果字典
        """
        try:
            # 检查熔断器状态，如果正在恢复，重置降级策略
            circuit_breaker_status = self.circuit_breaker.get_status()
            if circuit_breaker_status['state'] == 'half_open' and self.fallback_strategy.is_in_error_mode():
                logger.info("熔断器正在恢复，重置降级策略")
                self.fallback_strategy.reset_fallback()
            
            # 检查是否处于错误模式（只有在熔断器也打开时才完全拒绝）
            # 但如果熔断器已经超时，应该允许尝试恢复，而不是一直拒绝
            if self.fallback_strategy.is_in_error_mode() and circuit_breaker_status['state'] == 'open':
                # 检查是否已经超过恢复超时时间
                if (circuit_breaker_status['last_failure_time'] is not None and 
                    time.time() - circuit_breaker_status['last_failure_time'] >= self.circuit_breaker.recovery_timeout):
                    logger.info("熔断器超时，允许尝试恢复")
                    # 重置降级策略，允许尝试恢复
                    self.fallback_strategy.reset_fallback()
                else:
                    logger.info("熔断器开启且处于错误模式，拒绝请求")
                    return self._get_error_response("搜索服务暂时不可用，请稍后重试")
            
            # 尝试从本地缓存查询
            current_engine = self.fallback_strategy.get_current_engine()
            if current_engine:
                response_data = local_query(query, current_engine)
                if response_data:
                    logger.info(f"本地缓存命中: query={query}")
                    adapter = SearchAdapterFactory.get_adapter(current_engine)
                    return adapter.parse_response(response_data)
            
            # 正确的逻辑层次：熔断器在最外层，重试策略在熔断器内部
            # 这样熔断器OPEN状态会立即失败，不会触发重试
            return await self._execute_protected_search_with_retry(query)
            
        except CircuitBreakerOpenError as e:
            # 熔断器打开异常，返回降级响应
            logger.warning(f"熔断器打开，使用降级响应: {str(e)}")
            return self._get_fallback_response(query)
            
        except Exception as e:
            logger.error(f"搜索查询失败: {str(e)}")
            # 根据异常类型决定是否降级
            self._handle_search_error(str(e))
            
            # 只有重试策略完全失败后，才触发降级策略
            self.fallback_strategy.escalate_fallback(str(e))
            
            # 重新抛出异常，让熔断器能够记录这次失败
            raise
    
    async def _execute_protected_search_with_retry(self, query: str) -> Dict[str, Any]:
        """执行带熔断保护和重试的搜索"""
        
        # 使用熔断器包装重试策略执行搜索
        async def protected_search():
            return await self.retry_strategy.execute_with_retry(self._execute_raw_search, query)
        
        return await self.circuit_breaker.call(protected_search)
    
    async def _execute_raw_search(self, query: str) -> Dict[str, Any]:
        """执行原始搜索（不带重试和熔断）"""
        current_engine = self.fallback_strategy.get_current_engine()
        if not current_engine:
            raise Exception("没有可用的搜索引擎")
        
        logger.info(f"执行搜索: query={query}, engine={current_engine}")
        
        # 获取搜索引擎适配器
        try:
            adapter = SearchAdapterFactory.get_adapter(current_engine)
        except ValueError as e:
            raise ValueError(f"不支持的搜索引擎: {current_engine}")

        # 获取API URL
        api_url = adapter.get_api_url()
        if not api_url:
            raise ValueError(f"搜索引擎{current_engine}的API URL未配置")

        # 准备API请求格式
        api_request = adapter.prepare_request(query)
        logger.debug(f"准备的API请求: {api_request}")

        # 直接调用API，不使用重试策略，让降级策略优先处理
        async def api_call():
            timeout = httpx.Timeout(10.0)
            async with httpx.AsyncClient(timeout=timeout) as client:
                headers = adapter.prepare_headers()
                method = adapter.config.get('method', 'POST').upper()
                
                logger.debug(f"发送请求到 {api_url}, 方法: {method}")
                
                if method == 'GET':
                    response = await client.get(api_url, params=api_request, headers=headers)
                else:
                    response = await client.post(api_url, json=api_request, headers=headers)

                response.raise_for_status()
                logger.debug(f"API响应状态: {response.status_code}")
                return response.json()
        
        # 直接调用API，不使用重试策略
        # 让异常直接传递给熔断器，不在内部捕获
        response_data = await api_call()
        
        # 保存结果到本地存储
        save_search_result(query, current_engine, response_data)
        
        # 解析响应
        result = adapter.parse_response(response_data)
        
        # 搜索成功，重置降级级别
        self.fallback_strategy.reset_fallback()
        
        return result
    
    def _handle_search_error(self, error_message: str):
        """处理搜索错误，决定是否降级"""
        # 只有在重试策略完全失败后，才根据错误类型决定是否降级
        # 单次失败不会立即触发降级，而是由重试策略处理
        error_lower = error_message.lower()
        
        # 记录错误日志，但不立即触发降级
        if any(keyword in error_lower for keyword in ['timeout', 'network', 'unavailable', 'connection', '401', 'unauthorized', 'authentication']):
            logger.warning(f"检测到可降级错误类型: {error_message}")
        else:
            logger.warning(f"检测到其他错误类型: {error_message}")
    
    def _get_fallback_response(self, query: str) -> Dict[str, Any]:
        """获取降级响应"""
        # 尝试从其他搜索引擎的缓存中获取结果
        search_api_config = get_search_api_config()
        
        for engine in search_api_config.keys():
            if engine != self.fallback_strategy.get_current_engine():
                response_data = local_query(query, engine)
                if response_data:
                    logger.info(f"降级模式下从{engine}缓存获取结果")
                    adapter = SearchAdapterFactory.get_adapter(engine)
                    return adapter.parse_response(response_data)
        
        # 没有缓存数据，返回空结果
        logger.warning(f"降级模式下无缓存数据: {query}")
        return {"result": []}
    

    
    def _get_error_response(self, message: str) -> Dict[str, Any]:
        """获取错误响应"""
        return {
            "result": [],
            "error": message,
            "fallback_info": self.fallback_strategy.get_fallback_info()
        }
    
    def get_status(self) -> Dict[str, Any]:
        """获取搜索服务状态"""
        return {
            "circuit_breaker": self.circuit_breaker.get_status(),
            "fallback_strategy": self.fallback_strategy.get_fallback_info()
        }

# 创建全局搜索实例
search = CommonSearch()