from pydantic_settings import BaseSettings
from typing import Dict, List
import os
import json


class Settings(BaseSettings):
    # 应用配置
    APP_NAME: str = "FastGate"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = False
    DEVELOPMENT_MODE: bool = False  # 开发模式，用于模拟后端服务

    # 服务器配置
    HOST: str = "0.0.0.0"
    PORT: int = 8000

    # API密钥
    API_KEY: str = ""

    # JWT密钥
    JWT_SECRET_KEY: str = "fastgate_default_secret_key_2024"

    # 数据库配置
    DATABASE_URL: str = "mysql+pymysql://root:123456@localhost:3306/fastgate"

    # 新增的配置项
    MODEL_NAME: str = ""
    BASE_URL: str = ""
    WANDB_API_KEY: str = ""
    LANGSMITH_API_KEY: str = ""
    LANGSMITH_TRACING: bool = False
    LANGSMITH_ENDPOINT: str = ""
    XIEZUO_WEBHOOK_URL: str = ""

    class Config:
        env_file = ".env"


settings = Settings()