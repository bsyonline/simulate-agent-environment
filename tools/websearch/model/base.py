from pydantic import BaseModel
from typing import Optional, Any, Dict, List, Union


class BaseResponse(BaseModel):
    """基础响应模型"""
    code: int = 200
    message: str = "success"
    result: Optional[Any] = None

class SuccessResponse(BaseResponse):
    """成功响应模型"""
    code: int = 200
    message: str = "success"
    result: Optional[Any] = None

class ErrorResponse(BaseResponse):
    """错误响应模型"""
    code: int = 500
    message: str = "error"
    result: Optional[Any] = None
    error: Optional[str] = None

class PaginationResponse(BaseResponse):
    """分页响应模型"""
    code: int = 200
    message: str = "success"
    result: Optional[List[Any]] = None
    pagination: Optional[Dict[str, Union[int, bool]]] = None