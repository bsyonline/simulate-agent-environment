from typing import List
from fastgate.model.base import SuccessResponse, ErrorResponse
from fastgate.model.service import ServiceCreate, ServiceResponse, Service
from fastgate.core.db import get_db, SessionLocal
from datetime import datetime, timedelta
from fastapi import APIRouter, HTTPException, Depends
from sqlalchemy.orm import Session

from fastgate.model.user import LoginRequest, User, UserCreate
from fastgate.utils.jwt import verify_password, create_access_token, validate_token

router = APIRouter(prefix="/admin", tags=["admin"])

def get_db_session():
    """获取数据库会话"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@router.post("/add_service", response_model=ServiceResponse)
def register_service(service: ServiceCreate, db: Session = Depends(get_db_session)):
    """注册新服务"""
    # 检查服务是否已存在
    db_service = db.query(Service).filter(Service.name == service.name).first()
    if db_service:
        raise HTTPException(status_code=400, detail="服务已存在")

    # 创建新服务
    db_service = Service(
        name=service.name,
        url=service.url,
        prefix=service.prefix,
        description=service.description
    )
    db.add(db_service)
    db.commit()
    db.refresh(db_service)
    return db_service


@router.put("/update_service/{service_name}", response_model=ServiceResponse)
def update_service(service_name: str, service: ServiceCreate, db: Session = Depends(get_db_session)):
    """更新服务信息"""
    db_service = db.query(Service).filter(Service.name == service_name).first()
    if not db_service:
        raise HTTPException(status_code=404, detail="服务未找到")

    # 更新服务信息
    db_service.name = service.name
    db_service.url = service.url
    db_service.prefix = service.prefix
    db_service.description = service.description
    db_service.status = service.status
    db.commit()
    db.refresh(db_service)
    return db_service


@router.delete("/delete_service/{service_name}")
def unregister_service(service_name: str, db: Session = Depends(get_db_session)):
    """注销服务"""
    db_service = db.query(Service).filter(Service.name == service_name).first()
    if not db_service:
        raise HTTPException(status_code=404, detail="服务未找到")

    db.delete(db_service)
    db.commit()
    return {"message": f"服务 {service_name} 已注销"}


@router.get("/get_service/{service_name}", response_model=ServiceResponse)
def get_service(service_name: str, db: Session = Depends(get_db_session)):
    """获取服务信息"""
    db_service = db.query(Service).filter(Service.name == service_name).first()
    if not db_service:
        raise HTTPException(status_code=404, detail="服务未找到")
    return db_service


@router.get("/list_services", response_model=List[ServiceResponse])
def list_services(skip: int = 0, limit: int = 100, db: Session = Depends(get_db_session)):
    """列出所有服务"""
    services = db.query(Service).offset(skip).limit(limit).all()
    return services


@router.get("/refresh")
def reload_routes(skip: int = 0, limit: int = 100, db: Session = Depends(get_db_session)):
    """刷新路由"""
    from fastgate.core.gateway import gateway
    gateway.reload_routes()
    return {"message": "路由已刷新"}