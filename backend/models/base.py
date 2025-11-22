from sqlalchemy import Column, Integer, DateTime, func
from core.database import Base


class BaseModel(Base):
    """基础模型，包含通用字段"""
    __abstract__ = True
    
    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())