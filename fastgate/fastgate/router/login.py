from typing import List
from fastgate.model.base import SuccessResponse, ErrorResponse
from fastgate.model.service import ServiceCreate, ServiceResponse, Service
from fastgate.core.db import get_db, SessionLocal
from datetime import datetime, timedelta
from fastapi import APIRouter, HTTPException, Depends
from sqlalchemy.orm import Session

from fastgate.model.user import LoginRequest, User, UserCreate
from fastgate.utils.jwt import verify_password, create_access_token, validate_token

router = APIRouter(prefix="", tags=["login"])

@router.post("/login", response_model=SuccessResponse)
async def login(login_request: LoginRequest, db: Session = Depends(get_db)):
    """用户登录接口"""
    # 从数据库获取用户
    user = db.query(User).filter(User.username == login_request.username).first()
    if not user or not verify_password(login_request.password, user.hashed_password):
        return ErrorResponse(
            code=401,
            message="用户名或密码错误",
            result=None
        )

    # 创建访问令牌
    access_token_expires = timedelta(minutes=30)
    access_token = create_access_token(
        data={"sub": user.username, "role": user.role},
        expires_delta=access_token_expires
    )

    return SuccessResponse(
        code=200,
        message="登录成功",
        result={
            "access_token": access_token,
            "token_type": "bearer",
            "expires_in": access_token_expires.total_seconds()
        }
    )


@router.get("/verify")
async def verify_auth(payload: dict = Depends(validate_token)):
    """验证令牌接口"""
    return SuccessResponse(
        code=200,
        message="验证成功",
        result={
            "username": payload.get("sub"),
            "role": payload.get("role")
        }
    )


@router.post("/register", response_model=SuccessResponse)
async def register_user(user_create: UserCreate, db: Session = Depends(get_db)):
    """用户注册接口"""
    # 检查用户是否已存在
    existing_user = db.query(User).filter(User.username == user_create.username).first()
    if existing_user:
        return ErrorResponse(
            code=400,
            message="用户名已存在",
            result=None
        )

    # 创建新用户
    user = User(
        username=user_create.username,
        email=user_create.email,
        role=user_create.role
    )
    user.set_password(user_create.password)

    try:
        db.add(user)
        db.commit()
        db.refresh(user)

        return SuccessResponse(
            code=200,
            message="用户注册成功",
            result={
                "id": user.id,
                "username": user.username,
                "email": user.email,
                "role": user.role
            }
        )
    except Exception as e:
        db.rollback()
        return ErrorResponse(
            code=500,
            message=f"注册失败: {str(e)}",
            result=None
        )