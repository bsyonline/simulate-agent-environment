import json
import logging

logger = logging.getLogger(__name__)

# 配置类
class Config:
    def __init__(self, config_path="config/config.json"):
        self.config_path = config_path
        self.data = {}
        self.load_config()

    def load_config(self):
        """从JSON文件加载配置"""
        try:
            with open(self.config_path, 'r', encoding='utf-8') as f:
                self.data = json.load(f)
            logger.info(f"配置文件加载成功: {self.config_path}")
        except Exception as e:
            logger.error(f"加载配置文件失败: {e}")
            raise

    def get(self, key, default=None):
        """获取配置值"""
        keys = key.split('.')
        value = self.data
        for k in keys:
            if isinstance(value, dict) and k in value:
                value = value[k]
            else:
                return default
        return value

    @property
    def app_name(self):
        return self.get('app_name', 'WebSearch')

    @property
    def app_version(self):
        return self.get('app_version', '1.0.0')

    @property
    def host(self):
        return self.get('host', '0.0.0.0')

    @property
    def port(self):
        return self.get('port', 12001)

    @property
    def search_apis(self):
        return self.get('search_apis', {})

    @property
    def storage_config(self):
        return self.get('storage', {
            'type': 'rocksdb',
            'config': {'db_path': 'local_storage.db'}
        })

    @property
    def cache_config(self):
        return self.get('cache', {
            'type': 'memory',
            'config': {'expire_time': 60}
        })


# 创建全局配置实例
config = Config()