# WebSearch Tool

WebSearch是一个基于多种搜索引擎API的搜索工具，支持本地缓存和多种存储后端。

## 功能特性

- 支持多种搜索引擎API（百度、Google等）
- 本地缓存机制提升查询效率
- 多种本地存储后端支持：
  - RocksDB存储
  - Mock存储（内存存储）
  - MongoDB存储（新增）

## 安装依赖

```bash
pip install -r requirements.txt
```

## 配置说明

配置文件位于 `config/config.json`，包含以下主要配置项：

### 基础配置
```json
{
  "app_name": "WebSearch",
  "app_version": "1.0.0",
  "host": "0.0.0.0",
  "port": 12001
}
```

### 存储配置

#### 默认存储配置
```json
"storage": {
  "type": "mock",
  "config": {
    "db_path": "local_storage.db"
  }
}
```

#### MongoDB存储配置
```json
"mongodb_storage": {
  "type": "mongodb",
  "config": {
    "connection_string": "mongodb://localhost:27017/",
    "database_name": "websearch",
    "collection_name": "search_results"
  }
}
```

要使用MongoDB存储，请将`storage`配置替换为`mongodb_storage`配置。

### 缓存配置
```json
"cache": {
  "type": "memory",
  "config": {
    "expire_time": 60
  }
}
```

### 搜索API配置
```json
"search_apis": {
  "baidu": {
    "url": "https://qianfan.baidubce.com/v2/ai_search/chat/completions",
    "api_key": "${BAIDU_API_KEY}",
    "method": "POST",
    "default": true
  }
}
```

## 启动服务

```bash
python main.py
```

## MongoDB存储使用说明

### 安装MongoDB

在MacOS上使用Homebrew安装MongoDB：
```bash
brew tap mongodb/brew
brew install mongodb-community
```

### 启动MongoDB服务

```bash
brew services start mongodb-community
```

### 配置MongoDB存储

在`config/config.json`中配置MongoDB存储：
```json
"storage": {
  "type": "mongodb",
  "config": {
    "connection_string": "mongodb://localhost:27017/",
    "database_name": "websearch",
    "collection_name": "search_results"
  }
}
```

### MongoDB存储特性

1. **高性能**：利用MongoDB的索引机制提升查询速度
2. **持久化存储**：数据持久化存储在磁盘上
3. **可扩展性**：支持MongoDB集群部署
4. **灵活查询**：支持复杂的查询条件

### 配置修复说明

在早期版本中，MongoDB存储类存在配置加载问题，直接从全局配置中读取参数而不是使用构造函数传递的参数。此问题已在最新版本中修复，现在MongoDB存储能正确加载和使用配置文件中的连接参数。

## 开发指南

### 添加新的存储类型

1. 在`search/local_storage/`目录下创建新的存储实现类
2. 继承`LocalStorage`基类并实现所有抽象方法
3. 在`StorageFactory`中注册新的存储类型
4. 更新`__init__.py`导出新类

### 存储接口说明

所有存储实现都需要继承`LocalStorage`基类并实现以下方法：

- `query(query: str, engine: str) -> Dict[str, Any]`：查询数据
- `save(query: str, engine: str, result: Dict[str, Any]) -> None`：保存数据

## 依赖说明

- FastAPI：Web框架
- Uvicorn：ASGI服务器
- HTTPX：HTTP客户端
- Pydantic：数据校验
- python-dotenv：环境变量管理
- python-rocksdb：RocksDB存储支持
- pymongo：MongoDB存储支持