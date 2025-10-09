import httpx

from fastgate.core.auth import AuthMiddleware
from fastgate.utils.logger import get_logger
from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware
import json
from typing import Dict, Any, Optional
from fastgate.core.config import settings
from fastgate.core.db import SessionLocal
from fastgate.model.service import Service

logger = get_logger(__name__)

class Gateway:
    def __init__(self):
        self.app = FastAPI(title=settings.APP_NAME, version=settings.APP_VERSION)
        self.app.add_middleware(AuthMiddleware)
        self.client = httpx.AsyncClient()
        self._setup_routes()

    def _setup_routes(self):
        # 包含静态路由（登录、管理等）
        self._load_static_routes()
        
        # 动态添加已注册服务的路由处理器
        self._load_dynamic_route()
        
        # 添加根路径处理器（在动态路由之后添加，确保不会被覆盖）
        self.app.add_api_route("/", self.root_handler, methods=["GET"])

    def _load_static_routes(self):
        """注册静态路由模块"""
        try:
            logger.info("-"*10 + "开始注册静态路由" + "-"*10)
            import os
            import importlib
            from pathlib import Path
            
            # 获取路由器目录路径
            router_dir = Path(__file__).parent.parent / "router"
            
            # 扫描路由器目录中的所有Python文件
            for file_path in router_dir.glob("*.py"):
                if file_path.name == "__init__.py" or file_path.name.startswith("_"):
                    continue
                    
                # 提取模块名（去掉.py后缀）
                module_name = file_path.stem
                
                try:
                    # 动态导入模块
                    module = importlib.import_module(f"fastgate.router.{module_name}")
                    
                    # 检查模块是否有router属性
                    if hasattr(module, 'router'):
                        self.app.include_router(module.router)
                        logger.info(f"成功包含路由模块: {module_name}")
                    else:
                        logger.warning(f"模块 {module_name} 没有router属性，跳过")
                        
                except ImportError as e:
                    logger.error(f"导入路由模块 {module_name} 失败: {e}")
                except Exception as e:
                    logger.error(f"包含路由模块 {module_name} 时发生错误: {e}")

            logger.info("-"*10 + "静态路由注册完成" + "-"*10)
            
        except Exception as e:
            logger.error(f"扫描路由目录失败: {e}")

    def _load_dynamic_route(self):
        """
        从数据库加载路由配置
        """
        try:
            logger.info("-"*10 + "开始注册动态路由" + "-"*10)
            db = SessionLocal()
            services = db.query(Service).all()
            db.close()
            
            # 获取已注册的服务路径，用于检查重复
            registered_service_paths = set()
            for route in self.app.routes:
                if hasattr(route, 'path') and route.path and "{full_path:path}" in route.path:
                    # 从路径中提取服务路径（去掉/{full_path:path}部分）
                    service_path = route.path.replace("/{full_path:path}", "")
                    registered_service_paths.add(service_path)
            
            logger.info(f"当前已注册的服务路径: {registered_service_paths}")
            
            for service in services:
                name, url, prefix = service.name, service.url, service.prefix
                if prefix == "/":
                    logger.warning(f"跳过根路径服务 {name}，避免覆盖根路径处理器")
                    continue

                # 检查服务是否已经注册
                if prefix in registered_service_paths:
                    logger.info(f"服务 {name} 已注册，跳过: {prefix}")
                    continue

                # 直接创建最终的路由处理器，使用默认参数避免闭包问题
                async def service_handler(request: Request, service_name=name, service_url=url, service_prefix=prefix):
                    logger.info(f"处理服务 {service_name} 的请求，路径: {request.url.path}")
                    return await self._handle_request(request, service_prefix, service_url)

                # 只注册一个通配路由
                full_path = f"{prefix}/{{full_path:path}}" if prefix != "/" else "/{full_path:path}"
                self.app.add_api_route(
                    full_path,
                    service_handler,
                    methods=["GET", "POST", "PUT", "DELETE", "PATCH", "OPTIONS", "HEAD"]
                )
                logger.info(f"为服务 {name} 添加路由: {full_path}")

                # 如果需要，单独处理不带路径的情况
                if not prefix.endswith("/"):
                    self.app.add_api_route(
                        prefix + "/",  # 显式添加斜杠
                        service_handler,
                        methods=["GET", "POST", "PUT", "DELETE", "PATCH", "OPTIONS", "HEAD"]
                    )
                    logger.info(f"为服务 {name} 添加路由: {prefix}/")
            logger.info("-"*10 + "动态路由注册完成" + "-"*10)
        except Exception as e:
            logger.error(f"从数据库加载服务信息失败: {e}")

    async def root_handler(self):
        """根路径处理器"""
        return {
            "message": f"Welcome to {settings.APP_NAME}",
            "version": settings.APP_VERSION
        }

    def reload_routes(self):
        """重新加载所有路由"""
        self._load_dynamic_route()

    async def _handle_request(self, request: Request, route_path: str, url: str) -> Response:
        """处理请求的核心逻辑"""
        try:
            logger.info(
                f"Handling request for path: {request.url.path} with route_path: {route_path}, service_url: {url}")
            
            # 确保路径正确处理，避免重复的斜杠
            if request.url.path.startswith(route_path):
                remaining_path = request.url.path[len(route_path):]
                # 确保路径以斜杠开头，除非它是空的
                if remaining_path and not remaining_path.startswith("/"):
                    remaining_path = "/" + remaining_path
            else:
                remaining_path = request.url.path

            # 构建目标URL，避免重复的斜杠
            # 确保服务URL不以斜杠结尾
            if url.endswith("/"):
                url = url[:-1]
            
            # 确保remaining_path以斜杠开头（除非是空的）
            if remaining_path and not remaining_path.startswith("/"):
                remaining_path = "/" + remaining_path
            
            # 构建最终的目标URL
            if not remaining_path:
                target_url = url
            else:
                target_url = url + remaining_path
            
            # 获取请求方法和内容
            method = request.method
            headers = dict(request.headers)
            body = await request.body()

            # 记录详细的请求信息
            logger.info(f"Forwarding {method} request to: {target_url}")
            logger.info(f"Remaining path: '{remaining_path}'")
            logger.info(f"Service URL: '{url}'")
            logger.info(f"Target URL: '{target_url}'")
            
            # 转发请求
            response = await self.client.request(
                method=method,
                url=target_url,
                headers=headers,
                content=body
            )

            # 构建响应
            response_headers = dict(response.headers)
            # 移除可能冲突的头部
            response_headers.pop("content-length", None)
            response_headers.pop("connection", None)
            response_headers.pop("transfer-encoding", None)

            return Response(
                content=response.content,
                status_code=response.status_code,
                headers=response_headers
            )

        except httpx.TimeoutException:
            logger.error(f"Request timeout when forwarding to: {url}")
            return JSONResponse(
                status_code=504,
                content={"error": "Request timeout"}
            )
        except httpx.RequestError as e:
            logger.error(f"Request error when forwarding: {str(e)}")
            return JSONResponse(
                status_code=502,
                content={"error": f"Request error: {str(e)}"}
            )
        except Exception as e:
            logger.error(f"Unexpected error: {str(e)}")
            return JSONResponse(
                status_code=500,
                content={"error": f"Internal server error: {str(e)}"}
            )


    async def shutdown(self):
        """关闭网关"""
        await self.client.aclose()

gateway = Gateway()
app = gateway.app