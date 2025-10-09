import uvicorn
from contextlib import asynccontextmanager
import logging
import sys
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from router.search import SearchQueryResponse

from config.config import config
from router.search import router as search_router

# 配置日志
logging.basicConfig(
    level=logging.DEBUG,  # 设置日志级别为DEBUG，这样debug日志也会输出
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout),  # 输出到控制台
        logging.FileHandler('logs/app.log')  # 输出到文件
    ]
)

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期事件"""
    # 启动时运行的代码
    logger.info(f"启动 {config.app_name} v{config.app_version}")
    logger.info(f"监听地址: http://{config.host}:{config.port}")
    logger.info(f"日志文件: logs/app.log")
    logger.info("应用启动完成")
    yield
    logger.info("应用已关闭")


app = FastAPI(lifespan=lifespan)

# 注册全局异常处理器
@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    """统一处理HTTPException，将其转换为SearchQueryResponse格式"""
    # 创建SearchQueryResponse对象
    response = SearchQueryResponse(
        result=[],
        code=exc.status_code,
        message=exc.detail
    )
    
    # 返回JSON响应
    return JSONResponse(
        status_code=exc.status_code,
        content=response.dict()
    )

# 注册搜索路由
app.include_router(search_router)

if __name__ == "__main__":
    uvicorn.run(
        "main:app",
        host=config.host,
        port=config.port
    )