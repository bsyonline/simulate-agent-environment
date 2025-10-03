from abc import ABC, abstractmethod
from typing import Dict, Any, List, Optional
import os
import json


# 加载搜索API配置
def load_search_api_config():
    """
    从配置文件加载搜索API配置

    Returns:
        搜索API配置字典
    """
    try:
        config_path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
                                   'websearch', 'config', 'config.json')
        with open(config_path, 'r') as f:
            data = json.load(f)
            return data.get('search_apis', {})
    except Exception as e:
        print(f"加载搜索API配置失败: {e}")
        # 返回默认配置
        return {
            "baidu": {
                "url": "https://api.baidu.com/search",
                "search_source": "baidu_search_v2",
                "default": True
            }
        }


# 解析配置中的环境变量
def resolve_env_vars(config_value: str) -> str:
    """
    解析配置值中的环境变量

    Args:
        config_value: 可能包含环境变量的配置值

    Returns:
        解析后的配置值
    """
    if isinstance(config_value, str) and config_value.startswith('${') and config_value.endswith('}'):
        env_var_name = config_value[2:-1]
        return os.getenv(env_var_name, config_value)
    return config_value


# 加载搜索API配置
search_api_config = load_search_api_config()


class SearchAdapter(ABC):
    """
    搜索适配器接口，定义了所有搜索适配器必须实现的方法
    """

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """
        初始化搜索适配器

        Args:
            config: 适配器配置
        """
        self.config = config or {}
        # 解析配置中的环境变量
        self._resolve_config_env_vars()

    def _resolve_config_env_vars(self):
        """
        解析配置中的环境变量
        """
        for key, value in self.config.items():
            if isinstance(value, str):
                self.config[key] = resolve_env_vars(value)
            elif isinstance(value, dict):
                # 递归解析嵌套字典中的环境变量
                for nested_key, nested_value in value.items():
                    if isinstance(nested_value, str):
                        value[nested_key] = resolve_env_vars(nested_value)

    @abstractmethod
    def prepare_request(self, query: str) -> Dict[str, Any]:
        """
        将统一的查询格式转换为特定API所需的请求格式

        Args:
            query: 搜索查询字符串

        Returns:
            特定API所需的请求格式
        """
        pass

    @abstractmethod
    def parse_response(self, response: Dict[str, Any]) -> Dict[str, List[Dict[str, str]]]:
        """
        将特定API的响应格式解析为统一的格式

        Args:
            response: 特定API返回的响应

        Returns:
            统一格式的响应，格式为 {"result": [{"content": "内容"}]}
        """
        pass

    def get_api_url(self) -> str:
        """
        获取API URL

        Returns:
            API URL字符串
        """
        return self.config.get('url', '')

    def get_api_key(self) -> str:
        """
        获取API密钥

        Returns:
            API密钥字符串
        """
        return self.config.get('api_key', '')


class BaiduSearchAdapter(SearchAdapter):
    """
    百度搜索API适配器
    """

    def prepare_request(self, query: str) -> Dict[str, Any]:
        """
        将统一查询转换为百度搜索API请求格式

        Args:
            query: 搜索查询字符串

        Returns:
            百度搜索API所需的请求格式
        """
        # 使用配置中的search_source，如果没有则使用默认值
        search_source = self.config.get('search_source', 'baidu_search_v2')

        # 如果配置中包含api_key，也可以添加到请求中
        request_data = {
            "messages": [
                {
                    "role": "user",
                    "content": query
                }
            ],
            "search_source": search_source
        }

        # 如果配置中有额外的请求参数，也可以添加进来
        if 'extra_params' in self.config:
            request_data.update(self.config['extra_params'])

        return request_data

    def parse_response(self, response: Dict[str, Any]) -> Dict[str, List[Dict[str, str]]]:
        """
        将百度搜索API响应解析为统一格式

        Args:
            response: 百度搜索API返回的响应

        Returns:
            统一格式的响应，格式为 {"result": [{"content": "内容"}]}
        """
        result = []

        # 检查响应中是否有references字段
        if "references" in response:
            for ref in response["references"]:
                # 提取content字段作为结果内容
                if "content" in ref:
                    result.append({"content": ref["content"]})

        return {"result": result}


class GoogleSearchAdapter(SearchAdapter):
    """
    Google搜索API适配器
    """

    def prepare_request(self, query: str) -> Dict[str, Any]:
        """
        将统一查询转换为Google搜索API请求格式

        Args:
            query: 搜索查询字符串

        Returns:
            Google搜索API所需的请求格式
        """
        # 从配置中获取API密钥和搜索引擎ID
        api_key = self.get_api_key()
        cx = self.config.get('cx', '')

        # 构建请求参数
        request_data = {
            "q": query,
            "key": api_key,
            "cx": cx
        }

        # 如果配置中有额外的请求参数，也可以添加进来
        if 'extra_params' in self.config:
            request_data.update(self.config['extra_params'])

        return request_data

    def parse_response(self, response: Dict[str, Any]) -> Dict[str, List[Dict[str, str]]]:
        """
        将Google搜索API响应解析为统一格式

        Args:
            response: Google搜索API返回的响应

        Returns:
            统一格式的响应，格式为 {"result": [{"content": "内容"}]}
        """
        result = []

        # 检查响应中是否有items字段
        if "items" in response:
            for item in response["items"]:
                # 提取snippet字段作为结果内容
                if "snippet" in item:
                    result.append({"content": item["snippet"]})

        return {"result": result}


class SearchAdapterFactory:
    """
    搜索适配器工厂类
    """

    @staticmethod
    def get_adapter(engine_name: str) -> SearchAdapter:
        """
        根据搜索引擎名称获取对应的适配器

        Args:
            engine_name: 搜索引擎名称

        Returns:
            对应的搜索适配器实例

        Raises:
            ValueError: 当不支持的搜索引擎名称时
        """
        # 确保搜索API配置已加载
        if not search_api_config:
            load_search_api_config()

        # 获取对应搜索引擎的配置
        engine_config = search_api_config.get(engine_name)
        if not engine_config:
            raise ValueError(f"不支持的搜索引擎: {engine_name}")

        # 根据搜索引擎名称创建对应的适配器
        if engine_name == "baidu":
            return BaiduSearchAdapter(engine_config)
        elif engine_name == "google":
            return GoogleSearchAdapter(engine_config)
        else:
            raise ValueError(f"不支持的搜索引擎: {engine_name}")