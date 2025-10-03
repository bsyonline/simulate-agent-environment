from pydantic import BaseModel
from typing import Optional, Any, Dict, List, Union
from datetime import datetime
from sqlalchemy import Column, Integer, String, DateTime, Text
from sqlalchemy.sql import func
from fastgate.core.db import Base


class Service(Base):
    __tablename__ = "services"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), unique=True, index=True, nullable=False)
    url = Column(String(255), nullable=False)
    prefix = Column(String(100), nullable=False)
    description = Column(Text, nullable=True)
    status = Column(Integer, default=0)
    created_at = Column(DateTime, default=func.now())
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now())


class ServiceCreate(BaseModel):
    name: str
    url: str
    prefix: str
    status: int = 0
    description: Optional[str] = None


class ServiceResponse(BaseModel):
    id: int
    name: str
    url: str
    prefix: str
    description: Optional[str] = None
    status: int
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True