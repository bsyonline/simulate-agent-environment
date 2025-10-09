import uvicorn
from contextlib import asynccontextmanager
from fastgate.core.gateway import gateway
from fastgate.core.config import settings
from fastgate.utils.logger import setup_logging, get_logger
from fastapi import FastAPI


setup_logging(
    level="DEBUG",  # 日志级别
    log_file="logs/app.log",  # 日志文件路径
    format_type="json"  # 使用JSON格式
)

logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期事件"""
    # 启动时运行的代码
    logger.info(f"启动 {settings.APP_NAME} v{settings.APP_VERSION}")
    logger.info(f"监听地址: http://{settings.HOST}:{settings.PORT}")
    logger.info(f"日志文件: logs/app.log")
    logger.info("应用启动完成")
    yield
    # 关闭时运行的代码
    logger.info("应用正在关闭...")
    await gateway.shutdown()
    logger.info("应用已关闭")


app = gateway.app

if __name__ == "__main__":
    uvicorn.run(
        "main:app",
        host=settings.HOST,
        port=settings.PORT
    )