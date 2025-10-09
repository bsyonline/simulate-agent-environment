"""
熔断器实现
"""
import asyncio
import time
from typing import Optional, Callable, Any
from enum import Enum
from utils.logger import get_logger

logger = get_logger("search.circuit_breaker")


class CircuitState(Enum):
    """熔断器状态"""
    CLOSED = "closed"  # 正常状态
    OPEN = "open"      # 熔断状态
    HALF_OPEN = "half_open"  # 半开状态


class CircuitBreaker:
    """
    熔断器类
    """
    
    def __init__(
        self,
        failure_threshold: int = 5,
        recovery_timeout: int = 60,
        half_open_max_attempts: int = 3
    ):
        """
        初始化熔断器
        
        Args:
            failure_threshold: 失败阈值，达到此值后熔断
            recovery_timeout: 恢复超时时间（秒）
            half_open_max_attempts: 半开状态最大尝试次数
        """
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout
        self.half_open_max_attempts = half_open_max_attempts
        
        self.state = CircuitState.CLOSED
        self.failure_count = 0
        self.last_failure_time: Optional[float] = None
        self.half_open_attempts = 0
        
    async def call(self, func: Callable, *args, **kwargs) -> Any:
        """
            断路器执行的函数调用

            Args:
                func: 要执行的函数（可以是异步函数）
                *args: 函数参数
                **kwargs: 函数关键字参数

            Returns:
                函数执行结果

            Raises:
                CircuitBreakerOpenError: 熔断器处于打开状态
                Exception: 函数执行异常
        """
        # 在调用函数前，先检查是否可以转换状态
        self._check_state_transition()
        
        if self.state == CircuitState.OPEN:
            raise CircuitBreakerOpenError(
                f"熔断器处于OPEN状态，请等待{self.recovery_timeout}秒后重试"
            )
        
        try:
            # 检查函数是否是异步函数
            if asyncio.iscoroutinefunction(func):
                result = await func(*args, **kwargs)
            else:
                result = func(*args, **kwargs)
            self._on_success()
            return result
        except Exception as e:
            self._on_failure()
            raise e
    
    def can_attempt_call(self) -> bool:
        """
            检查是否可以尝试调用

            Returns:
                是否可以尝试调用
        """
        # 先检查状态转换
        self._check_state_transition()
        return self.state != CircuitState.OPEN
    
    def _check_state_transition(self):
        """检查并执行状态转换"""
        if self.state == CircuitState.OPEN:
            # 检查是否应该进入半开状态
            if self._should_attempt_recovery():
                self.state = CircuitState.HALF_OPEN
                self.half_open_attempts = 0
                logger.info("熔断器从OPEN状态切换到HALF_OPEN状态")
    
    def _should_attempt_recovery(self) -> bool:
        """检查是否应该尝试恢复"""
        if self.last_failure_time is None:
            return False
        
        elapsed_time = time.time() - self.last_failure_time
        return elapsed_time >= self.recovery_timeout
    
    def _on_success(self):
        """成功回调"""
        if self.state == CircuitState.HALF_OPEN:
            self.half_open_attempts += 1
            if self.half_open_attempts >= self.half_open_max_attempts:
                # 半开状态下连续成功，恢复到关闭状态
                self.state = CircuitState.CLOSED
                self.failure_count = 0
                self.half_open_attempts = 0
                logger.info("熔断器从HALF_OPEN状态恢复到CLOSED状态")
        else:
            # 关闭状态下成功，重置失败计数
            self.failure_count = 0
    
    def _on_failure(self):
        """失败回调"""
        self.failure_count += 1
        self.last_failure_time = time.time()
        
        if self.state == CircuitState.HALF_OPEN:
            # 半开状态下失败，立即回到打开状态
            self.state = CircuitState.OPEN
            self.half_open_attempts = 0
            logger.warning("熔断器从HALF_OPEN状态回到OPEN状态")
        elif self.state == CircuitState.CLOSED and self.failure_count >= self.failure_threshold:
            # 关闭状态下达到失败阈值，进入打开状态
            self.state = CircuitState.OPEN
            logger.warning(f"熔断器进入OPEN状态，失败次数: {self.failure_count}")
    
    def get_status(self) -> dict:
        """获取熔断器状态"""
        return {
            "state": self.state.value,
            "failure_count": self.failure_count,
            "last_failure_time": self.last_failure_time,
            "half_open_attempts": self.half_open_attempts
        }


class CircuitBreakerOpenError(Exception):
    """熔断器打开异常"""
    pass