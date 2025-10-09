# FastGate

FastGate是一个基于FastAPI的现代化API网关，提供动态路由、认证授权、服务发现和负载均衡等功能。它支持多种数据库后端，具有良好的扩展性和高可用性设计。

## 功能特性

- **动态路由管理**：支持运行时动态添加、更新和删除服务路由
- **认证与授权**：基于JWT的用户认证和角色权限控制
- **服务注册与发现**：通过数据库实现服务注册与动态发现
- **请求转发**：智能请求转发和负载均衡
- **日志记录**：详细的请求日志和错误日志记录
- **RESTful API**：提供完整的管理API接口
- **多数据库支持**：支持SQLite、MySQL等多种数据库后端

## 项目结构

```
fastgate/
├── fastgate/
│   ├── core/           # 核心模块
│   │   ├── auth.py     # 认证中间件
│   │   ├── config.py   # 配置管理
│   │   ├── db.py       # 数据库连接
│   │   └── gateway.py  # 网关核心逻辑
│   ├── model/          # 数据模型
│   │   ├── base.py     # 基础模型
│   │   ├── service.py  # 服务模型
│   │   └── user.py     # 用户模型
│   ├── router/         # API路由
│   │   ├── admin.py    # 管理接口
│   │   └── login.py    # 登录接口
│   └── utils/          # 工具类
│       ├── jwt.py      # JWT工具
│       └── logger.py   # 日志工具
├── main.py             # 应用入口
├── requirements.txt    # 依赖列表
├── init_db.py         # 数据库初始化脚本
├── init_sqlite.sql    # SQLite初始化脚本
└── fastgate.db        # 默认SQLite数据库文件
```

## 安装依赖

```bash
pip install -r requirements.txt
```

### 依赖说明

- **FastAPI**: 现代、快速（高性能）的Web框架，用于构建API
- **Uvicorn**: ASGI服务器，用于运行FastAPI应用
- **HTTPX**: 异步HTTP客户端，用于请求转发
- **SQLAlchemy**: Python SQL工具包和ORM
- **Pydantic**: 数据验证和设置管理库
- **python-jose**: JWT实现库
- **passlib**: 密码哈希库
- **python-multipart**: 多部分表单数据解析
- **loguru**: 简单而强大的日志记录库
- **PyMySQL**: MySQL数据库驱动

## 配置说明

配置文件位于 `fastgate/core/config.py`，支持环境变量覆盖。

### 基础配置

```python
# 应用配置
APP_NAME: str = "FastGate"
APP_VERSION: str = "1.0.0"
HOST: str = "0.0.0.0"
PORT: int = 8000

# 数据库配置
DATABASE_URL: str = os.getenv("DATABASE_URL", "sqlite:///./fastgate.db")

# JWT配置
JWT_SECRET_KEY: str = os.getenv("JWT_SECRET_KEY", "fastgate-secret-key")
JWT_ALGORITHM: str = "HS256"
JWT_ACCESS_TOKEN_EXPIRE_MINUTES: int = 30

# API密钥
API_KEY: str = os.getenv("API_KEY", "fastgate-api-key")

# 默认管理员密码
DEFAULT_ADMIN_PASSWORD: str = os.getenv("DEFAULT_ADMIN_PASSWORD", "admin123")
```

### 环境变量配置

可以通过创建 `.env` 文件来覆盖默认配置：

```env
APP_NAME=MyFastGate
PORT=9000
DATABASE_URL=mysql+pymysql://user:password@localhost/fastgate
JWT_SECRET_KEY=my-super-secret-jwt-key
API_KEY=my-api-key
DEFAULT_ADMIN_PASSWORD=my-admin-password
```

## 数据库初始化

### SQLite（默认）

项目默认使用SQLite数据库，无需额外配置即可运行。

### MySQL配置

要使用MySQL数据库，请按以下步骤操作：

1. 安装MySQL数据库
2. 创建数据库和用户：
   ```sql
   CREATE DATABASE fastgate;
   CREATE USER 'fastgate'@'localhost' IDENTIFIED BY 'password';
   GRANT ALL PRIVILEGES ON fastgate.* TO 'fastgate'@'localhost';
   FLUSH PRIVILEGES;
   ```
3. 更新配置文件或环境变量：
   ```env
   DATABASE_URL=mysql+pymysql://fastgate:password@localhost/fastgate
   ```

### 初始化数据库

```bash
python init_db.py
```

该脚本会根据 `init_sqlite.sql` 文件创建表结构并插入默认数据。

## 启动服务

```bash
python main.py
```

服务启动后将在 `http://0.0.0.0:8000` 上监听。

### 查看服务状态

服务启动时会输出以下信息：
```
INFO:     启动 FastGate v1.0.0
INFO:     监听地址: http://0.0.0.0:8000
INFO:     日志文件: logs/app.log
INFO:     应用启动完成
```

## API接口文档

服务提供RESTful API接口，可通过访问 `http://localhost:8000/docs` 查看自动生成的API文档。

### 认证接口

#### POST /login

用户登录接口。

**请求示例：**
```json
{
  "username": "admin",
  "password": "admin123"
}
```

**响应示例：**
```json
{
  "code": 200,
  "message": "登录成功",
  "result": {
    "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
    "token_type": "bearer",
    "expires_in": 1800
  }
}
```

#### GET /verify

验证JWT令牌有效性。

**请求头：**
```
Authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...
```

**响应示例：**
```json
{
  "code": 200,
  "message": "验证成功",
  "result": {
    "username": "admin",
    "role": "admin"
  }
}
```

#### POST /register

用户注册接口（需要管理员权限）。

**请求头：**
```
Authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...
```

**请求示例：**
```json
{
  "username": "newuser",
  "password": "password123",
  "email": "user@example.com",
  "role": "user"
}
```

**响应示例：**
```json
{
  "code": 200,
  "message": "用户注册成功",
  "result": {
    "id": 2,
    "username": "newuser",
    "email": "user@example.com",
    "role": "user"
  }
}
```

### 管理接口

所有管理接口都需要管理员权限，需要在请求头中包含有效的JWT令牌。

#### POST /admin/add_service

注册新服务。

**请求头：**
```
Authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...
```

**请求示例：**
```json
{
  "name": "websearch-service",
  "url": "http://localhost:12001",
  "prefix": "/websearch",
  "description": "Web搜索服务",
  "status": 1
}
```

**响应示例：**
```json
{
  "id": 1,
  "name": "websearch-service",
  "url": "http://localhost:12001",
  "prefix": "/websearch",
  "description": "Web搜索服务",
  "status": 1,
  "created_at": "2023-01-01T00:00:00",
  "updated_at": "2023-01-01T00:00:00"
}
```

#### PUT /admin/update_service/{service_name}

更新服务信息。

**请求头：**
```
Authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...
```

**请求示例：**
```json
{
  "name": "websearch-service",
  "url": "http://localhost:12001",
  "prefix": "/search",
  "description": "Web搜索服务（更新）",
  "status": 1
}
```

#### DELETE /admin/delete_service/{service_name}

注销服务。

**请求头：**
```
Authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...
```

**响应示例：**
```json
{
  "message": "服务 websearch-service 已注销"
}
```

#### GET /admin/get_service/{service_name}

获取服务信息。

**请求头：**
```
Authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...
```

#### GET /admin/list_services

列出所有服务。

**请求头：**
```
Authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...
```

**响应示例：**
```json
[
  {
    "id": 1,
    "name": "websearch-service",
    "url": "http://localhost:12001",
    "prefix": "/search",
    "description": "Web搜索服务（更新）",
    "status": 1,
    "created_at": "2023-01-01T00:00:00",
    "updated_at": "2023-01-01T00:00:00"
  }
]
```

#### GET /admin/refresh

刷新路由配置。

**请求头：**
```
Authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...
```

**响应示例：**
```json
{
  "message": "路由已刷新"
}
```

## 认证机制

FastGate使用JWT（JSON Web Tokens）进行用户认证和授权。

### 默认用户

系统初始化时会创建一个默认管理员用户：
- 用户名：`admin`
- 密码：`admin123`

### 权限控制

- **普通用户**：只能进行登录和令牌验证
- **管理员用户**：可以访问所有管理接口

### 令牌使用

获取令牌后，在需要认证的接口请求头中添加：
```
Authorization: Bearer <access_token>
```

## 动态路由

FastGate支持动态路由配置，可以从数据库中加载服务路由并在运行时进行管理。

### 路由匹配规则

1. 服务通过`prefix`字段进行路由匹配
2. 请求路径匹配到服务前缀后，会将剩余路径转发到对应服务
3. 支持所有HTTP方法（GET、POST、PUT、DELETE等）

### 示例

假设注册了一个服务：
```json
{
  "name": "websearch-service",
  "url": "http://localhost:12001",
  "prefix": "/search"
}
```

当收到请求 `GET /search/query?keyword=ai` 时：
1. FastGate匹配到 `/search` 前缀
2. 将请求转发到 `http://localhost:12001/query?keyword=ai`

## 日志记录

系统使用loguru进行日志记录，默认日志文件位于`logs/app.log`。日志级别可在`main.py`中配置。

### 日志内容

- 应用启动和关闭信息
- 请求处理详情
- 错误和异常信息
- 数据库操作记录

## 故障排除

### 常见问题

1. **服务启动失败**：检查数据库连接配置是否正确
2. **路由未生效**：确认服务已正确注册并刷新路由
3. **认证失败**：检查JWT密钥配置和令牌有效期
4. **请求转发失败**：确认目标服务地址正确且可访问

### 监控指标

通过日志文件可以获取系统的运行状态信息，用于监控和故障排查。

## 扩展开发

### 添加新的路由模块

1. 在`fastgate/router/`目录下创建新的路由文件
2. 定义APIRouter并实现接口
3. 在`_load_static_routes`方法中会自动加载新路由

### 自定义中间件

1. 在`fastgate/core/`目录下创建中间件文件
2. 实现BaseHTTPMiddleware基类
3. 在网关初始化时添加中间件

### 数据库模型扩展

1. 在`fastgate/model/`目录下创建新的模型文件
2. 定义SQLAlchemy模型和Pydantic模型
3. 在数据库初始化脚本中添加表创建逻辑