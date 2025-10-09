from fastapi import Request, HTTPException
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware
from fastgate.core.config import settings
from fastgate.utils.logger import get_logger
import jwt
from typing import List, Optional

logger = get_logger(__name__)


class AuthMiddleware(BaseHTTPMiddleware):
    """API鉴权中间件"""

    def __init__(self, app, excluded_paths: Optional[List[str]] = None):
        super().__init__(app)
        self.excluded_paths = excluded_paths or []
        # 默认排除的路径
        self.excluded_paths.extend([
            "/docs",
            "/redoc",
            "/openapi.json",
            "/login",
            "/register"
        ])

    async def dispatch(self, request: Request, call_next):
        # 记录请求信息
        logger.debug(f"AuthMiddleware processing request: {request.method} {request.url.path}")

        # 检查是否是排除的路径
        is_excluded = self._is_excluded_path(request.url.path)
        logger.debug(f"Path {request.url.path} is excluded: {is_excluded}")

        if is_excluded:
            logger.debug(f"Skipping auth for excluded path: {request.url.path}")
            return await call_next(request)

        # 首先检查API密钥
        api_key = request.headers.get("X-API-Key")
        logger.debug(f"API Key from headers: {api_key}")

        if api_key and self._validate_api_key(api_key):
            # API密钥验证通过，添加服务标识到请求状态
            logger.debug("API key validation passed")
            request.state.user = {"role": "service", "api_key": api_key}
            return await call_next(request)

        # 获取Authorization头
        auth_header = request.headers.get("Authorization")
        logger.debug(f"Authorization header: {auth_header}")

        if not auth_header:
            logger.debug("No authorization header found, returning 401")
            return JSONResponse(
                status_code=401,
                content={
                    "code": 401,
                    "message": "缺少访问凭证",
                    "result": None
                }
            )

        # 验证令牌格式
        try:
            scheme, token = auth_header.split()
            if scheme.lower() != "bearer":
                raise ValueError("无效的认证方案")
        except ValueError:
            return JSONResponse(
                status_code=401,
                content={
                    "code": 401,
                    "message": "无效的认证头格式",
                    "result": None
                }
            )

        # 验证JWT令牌
        try:
            payload = jwt.decode(token, settings.JWT_SECRET_KEY, algorithms=["HS256"])
            # 将用户信息添加到请求状态中
            request.state.user = payload
        except jwt.ExpiredSignatureError:
            return JSONResponse(
                status_code=401,
                content={
                    "code": 401,
                    "message": "访问令牌已过期",
                    "result": None
                }
            )
        except jwt.PyJWTError:
            return JSONResponse(
                status_code=401,
                content={
                    "code": 401,
                    "message": "无效的访问令牌",
                    "result": None
                }
            )

        # 继续处理请求
        response = await call_next(request)
        return response

    def _is_excluded_path(self, path: str) -> bool:
        """检查路径是否在排除列表中"""
        logger.debug(f"Checking if path '{path}' is excluded. Excluded paths: {self.excluded_paths}")
        # 直接比较路径前缀
        for excluded_path in self.excluded_paths:
            if path.startswith(excluded_path):
                logger.debug(f"Path '{path}' starts with excluded path '{excluded_path}'")
                return True
        logger.debug(f"Path '{path}' is not excluded")
        return False

    def _validate_api_key(self, api_key: str) -> bool:
        """验证API密钥"""
        # 在实际应用中，这里应该查询数据库或配置文件验证API密钥
        # 现在我们简单地与环境变量中的API_KEY进行比较
        return api_key == settings.API_KEY