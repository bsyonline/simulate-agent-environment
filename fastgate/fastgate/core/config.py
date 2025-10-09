from pydantic_settings import BaseSettings
import os

class Settings(BaseSettings):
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
    
    class Config:
        env_file = ".env"

settings = Settings()