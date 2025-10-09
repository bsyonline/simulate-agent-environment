"""
降级策略实现
"""
from typing import List, Dict, Any, Optional, Callable
from enum import Enum
from utils.logger import get_logger

logger = get_logger("search.fallback")


class FallbackLevel(Enum):
    """降级级别"""
    PRIMARY = "primary"      # 主服务
    SECONDARY = "secondary"   # 备用服务
    LOCAL_ONLY = "local_only" # 仅使用本地服务
    ERROR = "error"          # 错误模式


class FallbackStrategy:
    """降级策略类"""
    
    def __init__(self, search_engines: List[str]):
        """
        初始化降级策略
        
        Args:
            search_engines: 可用的搜索引擎列表
        """
        self.search_engines = search_engines
        self.current_level = FallbackLevel.PRIMARY
        self.fallback_history = []
        
    def get_current_engine(self) -> Optional[str]:
        """
            根据当前降级级别获取搜索引擎

            Returns:
                搜索引擎名称或None
        """
        if self.current_level == FallbackLevel.PRIMARY:
            return self.search_engines[0] if self.search_engines else None
        elif self.current_level == FallbackLevel.SECONDARY:
            # 如果有多个搜索引擎，按顺序尝试
            if len(self.search_engines) > 1:
                # 返回第二个搜索引擎
                return self.search_engines[1]
            else:
                # 只有一个搜索引擎，直接降级到缓存模式
                return None
        elif self.current_level == FallbackLevel.LOCAL_ONLY:
            return None  # 仅使用缓存
        else:
            return None  # 错误模式
    
    def escalate_fallback(self, error_message: str = ""):
        """
            升级降级级别

            Args:
                error_message: 错误信息
        """
        if self.current_level == FallbackLevel.PRIMARY:
            if len(self.search_engines) > 1:
                self.current_level = FallbackLevel.SECONDARY
                logger.warning(f"降级到备用搜索引擎: {error_message}")
            else:
                self.current_level = FallbackLevel.LOCAL_ONLY
                logger.warning(f"降级到仅缓存模式: {error_message}")
        elif self.current_level == FallbackLevel.SECONDARY:
            # 在SECONDARY级别失败时，直接降级到LOCAL_ONLY，避免继续尝试失败的搜索引擎
            self.current_level = FallbackLevel.LOCAL_ONLY
            logger.warning(f"备用搜索引擎失败，降级到仅缓存模式: {error_message}")
        elif self.current_level == FallbackLevel.LOCAL_ONLY:
            self.current_level = FallbackLevel.ERROR
            logger.error(f"降级到错误模式: {error_message}")
        
        self.fallback_history.append({
            "level": self.current_level.value,
            "error": error_message,
            "timestamp": self._get_timestamp()
        })
    
    def reset_fallback(self):
        """重置降级级别到主服务"""
        if self.current_level != FallbackLevel.PRIMARY:
            logger.info("重置降级级别到主服务")
            self.current_level = FallbackLevel.PRIMARY
    
    def should_fallback_default_value(self) -> bool:
        """是否应该快速失败，降级到默认值模式"""
        return self.current_level in [FallbackLevel.LOCAL_ONLY, FallbackLevel.ERROR]
    
    def is_in_error_mode(self) -> bool:
        """是否处于错误模式"""
        return self.current_level == FallbackLevel.ERROR
    
    def get_fallback_info(self) -> Dict[str, Any]:
        """获取降级信息"""
        return {
            "current_level": self.current_level.value,
            "available_engines": self.search_engines,
            "current_engine": self.get_current_engine(),
            "fallback_history": self.fallback_history[-10:]  # 最近10条记录
        }
    
    def _get_timestamp(self) -> str:
        """获取时间戳"""
        from datetime import datetime
        return datetime.now().isoformat()


class RetryStrategy:
    """重试策略类"""
    
    def __init__(self, max_retries: int = 3, base_delay: float = 1.0):
        """
            初始化重试策略

            Args:
                max_retries: 最大重试次数
                base_delay: 基础延迟时间（秒）
        """
        self.max_retries = max_retries
        self.base_delay = base_delay
    
    async def execute_with_retry(
        self, 
        func: Callable, 
        *args, 
        **kwargs
    ) -> Any:
        """
            带重试的执行函数

            Args:
                func: 要执行的函数
                *args: 函数参数
                **kwargs: 函数关键字参数

            Returns:
                函数执行结果

            Raises:
                Exception: 重试次数用尽后抛出异常
        """
        import asyncio
        
        last_exception = None
        
        for attempt in range(self.max_retries + 1):  # +1 包括第一次尝试
            try:
                if asyncio.iscoroutinefunction(func):
                    result = await func(*args, **kwargs)
                else:
                    result = func(*args, **kwargs)
                
                if attempt > 0:
                    logger.info(f"重试成功，第{attempt}次重试")
                
                return result
                
            except Exception as e:
                last_exception = e
                
                if attempt < self.max_retries:
                    # 计算延迟时间（指数退避）
                    delay = self.base_delay * (2 ** attempt)
                    logger.warning(f"第{attempt + 1}次尝试失败，{delay}秒后重试: {str(e)}")
                    
                    await asyncio.sleep(delay)
                else:
                    logger.error(f"所有重试尝试均失败: {str(e)}")
        
        # 所有重试都失败，抛出最后一个异常
        raise last_exception