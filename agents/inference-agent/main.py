import uvicorn
from contextlib import asynccontextmanager
import chat
from fastapi import FastAPI
import logging

from config import config

logger = logging.getLogger("inference_agent_main")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期事件"""
    # 启动时运行的代码
    logger.info(f"启动 {config.app_name} v{config.app_version}")
    logger.info(f"监听地址: http://{config.host}:{config.port}")
    logger.info(f"日志文件: logs/app.log")
    logger.info("应用启动完成")
    yield
    # 关闭时运行的代码
    logger.info("应用已关闭")


app = FastAPI(lifespan=lifespan)

app.include_router(chat.router)


if __name__ == "__main__":
    uvicorn.run(
        "main:app",
        host=config.host,
        port=config.port
    )