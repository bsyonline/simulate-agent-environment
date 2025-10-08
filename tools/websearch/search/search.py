from abc import ABC, abstractmethod
from typing import List, Dict, Any, Optional
import logging
import os
import json
from search.websearch.adapter.search_adapter import SearchAdapterFactory, get_search_api_config
from config.config import config
from search.local_storage import StorageFactory
import httpx
import asyncio

logger = logging.getLogger("search")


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

    async def query(self, query: str) -> Dict[str, Any]:
        """
        查询数据

        Args:
            query: 查询字符串

        Returns:
            查询结果字典
        """
        try:
            # 确保搜索API配置已加载
            search_api_config = get_search_api_config()

            # 从配置中获取默认搜索引擎
            engine = None
            for engine_name, config in search_api_config.items():
                if config.get('default', False):
                    engine = engine_name
                    break
            
            response_data = local_query(query, engine)
            if not response_data:
                logger.info(f"本地存储未命中，执行搜索: query={query}, engine={engine}")
                # 获取搜索引擎适配器
                try:
                    adapter = SearchAdapterFactory.get_adapter(engine)
                    logger.info(f"使用搜索引擎: {engine}")
                except ValueError as e:
                    logger.error(e)
                    raise ValueError(f"不支持的搜索引擎: {engine}")

                # 获取API URL
                api_url = adapter.get_api_url()
                if not api_url:
                    logger.error(f"搜索引擎{engine}的API URL未配置")
                    raise ValueError(f"搜索引擎{engine}配置不完整")

                # 准备API请求格式
                api_request = adapter.prepare_request(query)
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
                    raise Exception(f"搜索API请求失败: {e.response.reason_phrase}")
                except httpx.RequestError as e:
                    logger.error(f"搜索API请求失败: 网络错误 {e}")
                    raise Exception("搜索服务暂时不可用")
                except asyncio.TimeoutError:
                    logger.error(f"搜索API请求超时")
                    raise Exception("搜索请求超时")

                save_search_result(query, engine, response_data)

            # 解析响应格式
            logger.debug(f"开始解析响应数据: {response_data}")
            result = adapter.parse_response(response_data)
            logger.debug(f"解析后的搜索结果: {result}")

            return result
            
        except Exception as e:
            logger.error(f"搜索查询失败: {str(e)}")
            raise

# 创建全局搜索实例
search = CommonSearch()