# WebSearch Tool

WebSearch是一个基于多种搜索引擎API的搜索工具，支持本地缓存和多种存储后端。该工具提供了高可用性和容错能力，通过熔断器、降级策略和重试机制确保服务的稳定性。

## 功能特性

- 支持多种搜索引擎API（百度、Google等）
- 本地缓存机制提升查询效率
- 多种本地存储后端支持：
  - RocksDB存储
  - Mock存储（内存存储）
  - MongoDB存储
- 高可用性设计：
  - 熔断器机制防止级联故障
  - 降级策略保证服务基本可用
  - 重试机制提高请求成功率
- RESTful API接口设计
- 日志记录和监控功能

## 项目结构

```
websearch/
├── cache/              # 缓存相关模块
├── config/             # 配置文件
├── model/              # 数据模型
├── router/             # API路由
├── search/             # 搜索核心逻辑
│   ├── websearch/      # 搜索引擎适配器
│   ├── local_storage/  # 本地存储实现
│   ├── circuit_breaker.py  # 熔断器实现
│   ├── fallback_strategy.py # 降级策略实现
│   └── search.py       # 搜索主逻辑
├── utils/              # 工具类
├── main.py             # 应用入口
└── requirements.txt    # 依赖列表
```

## 安装依赖

```bash
pip install -r requirements.txt
```

### 依赖说明

- **FastAPI**: 现代、快速（高性能）的Web框架，用于构建API
- **Uvicorn**: ASGI服务器，用于运行FastAPI应用
- **HTTPX**: 异步HTTP客户端，用于发起网络请求
- **Pydantic**: 数据验证和设置管理库
- **python-dotenv**: 从.env文件加载环境变量
- **python-rocksdb**: RocksDB键值存储的Python绑定
- **pymongo**: MongoDB官方Python驱动程序
- **loguru**: 简单而强大的日志记录库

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

#### 默认存储配置（MongoDB）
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

#### RocksDB存储配置
```json
"storage": {
  "type": "rocksdb",
  "config": {
    "db_path": "./data/rocksdb"
  }
}
```

#### Mock存储配置（内存存储）
```json
"storage": {
  "type": "mock",
  "config": {
    "db_path": "local_storage.db"
  }
}
```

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

服务启动后将在 `http://0.0.0.0:12001` 上监听。

### 查看服务状态

服务启动时会输出以下信息：
```
INFO:     启动 WebSearch v1.0.0
INFO:     监听地址: http://0.0.0.0:12001
INFO:     日志文件: logs/app.log
INFO:     应用启动完成
```

## API接口文档

服务提供RESTful API接口，可通过访问 `http://localhost:12001/docs` 查看自动生成的API文档。

### 搜索接口

#### POST /search/query_new

执行新的搜索查询，使用统一的搜索逻辑。

**请求示例：**
```json
{
  "query": "人工智能的发展历程"
}
```

**响应示例：**
```json
{
  "result": [
    {
      "content": "人工智能的发展可以追溯到20世纪50年代..."
    }
  ],
  "code": 200,
  "message": "success"
}
```

#### POST /search/query

使用搜索适配器的统一搜索接口（带缓存）。

**请求示例：**
```json
{
  "query": "机器学习算法分类"
}
```

**响应示例：**
```json
{
  "result": [
    {
      "content": "机器学习算法主要分为监督学习、无监督学习和强化学习..."
    }
  ],
  "code": 200,
  "message": "success"
}
```

### 管理接口

#### GET /search/engines

获取所有可用的搜索引擎列表。

**响应示例：**
```json
{
  "engines": [
    {
      "name": "baidu",
      "is_active": true,
      "description": ""
    }
  ]
}
```

#### GET /search/cache/status

获取缓存状态信息。

**响应示例：**
```json
{
  "cache_size": 10,
  "default_ttl": 60,
  "hits": 5,
  "misses": 3,
  "total_requests": 8,
  "hit_rate": 62.5
}
```

#### DELETE /search/cache/clear

清空所有缓存。

**响应示例：**
```json
{
  "message": "缓存已清空"
}
```

#### DELETE /search/cache/invalidate

使特定查询的缓存失效。

**参数：**
- query: 搜索查询字符串
- engine: 搜索引擎名称

**响应示例：**
```json
{
  "message": "查询 '人工智能' 在引擎 'baidu' 的缓存已失效"
}
```

#### GET /search/status

获取搜索服务状态信息（包括熔断器和降级策略状态）。

**响应示例：**
```json
{
  "circuit_breaker": {
    "state": "closed",
    "failure_count": 0,
    "last_failure_time": null,
    "half_open_attempts": 0
  },
  "fallback_strategy": {
    "current_level": "primary",
    "available_engines": ["baidu"],
    "current_engine": "baidu",
    "fallback_history": []
  }
}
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

## 高可用性设计

### 熔断器机制

当搜索服务连续失败达到阈值时，熔断器会打开，阻止后续请求发送到故障服务，在一段时间后进入半开状态尝试恢复。

配置参数：
- failure_threshold: 3 (3次失败后熔断)
- recovery_timeout: 30 (30秒后尝试恢复)
- half_open_max_attempts: 2 (半开状态最多尝试2次)

### 降级策略

当主搜索引擎不可用时，系统会自动切换到备用方案：
1. 尝试从其他搜索引擎的缓存中获取结果
2. 返回空结果集而不是错误响应

### 重试机制

对于临时性故障，系统会自动重试请求，默认重试2次，基础延迟时间为1秒。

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

### 添加新的搜索引擎适配器

1. 在`search/websearch/adapter/`目录下创建新的适配器类
2. 继承`BaseSearchAdapter`基类并实现所有抽象方法
3. 在`SearchAdapterFactory`中注册新的适配器
4. 在配置文件中添加相应的搜索引擎配置

### 搜索适配器接口说明

所有搜索引擎适配器都需要继承`BaseSearchAdapter`基类并实现以下方法：

- `get_api_url() -> str`: 获取API URL
- `prepare_request(query: str) -> Dict[str, Any]`: 准备API请求参数
- `prepare_headers() -> Dict[str, str]`: 准备请求头
- `parse_response(response: Dict[str, Any]) -> Dict[str, Any]`: 解析API响应

## 日志记录

系统使用loguru进行日志记录，默认日志文件位于`logs/app.log`。日志级别可在`main.py`中配置。

## 故障排除

### 常见问题

1. **服务启动失败**：检查MongoDB是否正常运行，配置文件是否正确
2. **搜索无结果**：检查API密钥是否正确配置，网络连接是否正常
3. **缓存未生效**：检查缓存配置，确认缓存过期时间设置

### 监控指标

通过`/search/status`和`/search/cache/status`接口可以获取系统的实时状态信息，用于监控和故障排查。