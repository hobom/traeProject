from sqlalchemy import Column, String, Text, Enum, Integer, ForeignKey, Boolean
from sqlalchemy.orm import relationship
import enum
from .base import BaseModel


class Role(str, enum.Enum):
    """用户角色枚举"""
    SUPER_ADMIN = "super_admin"
    ADMIN = "admin"
    OPERATOR = "operator"
    VIEWER = "viewer"


class User(BaseModel):
    """用户表"""
    __tablename__ = "users"
    
    username = Column(String(100), unique=True, nullable=False, index=True)
    email = Column(String(255), unique=True, nullable=False, index=True)
    password_hash = Column(String(255), nullable=False)
    full_name = Column(String(255))
    role = Column(Enum(Role), default=Role.VIEWER)
    is_active = Column(Boolean, default=True)
    is_verified = Column(Boolean, default=False)
    last_login = Column(Float)  # 最后登录时间戳
    
    # 关联关系
    api_keys = relationship("ApiKey", back_populates="user", cascade="all, delete-orphan")


class ApiKey(BaseModel):
    """API密钥表"""
    __tablename__ = "api_keys"
    
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    name = Column(String(255), nullable=False)
    api_key_hash = Column(String(255), nullable=False)
    is_active = Column(Boolean, default=True)
    expires_at = Column(Float)  # 过期时间戳
    last_used = Column(Float)  # 最后使用时间戳
    
    # 关联关系
    user = relationship("User", back_populates="api_keys")


class Permission(BaseModel):
    """权限表"""
    __tablename__ = "permissions"
    
    name = Column(String(100), unique=True, nullable=False)
    description = Column(Text)
    resource_type = Column(String(100), nullable=False)
    action = Column(String(100), nullable=False)  # create, read, update, delete


class RolePermission(BaseModel):
    """角色-权限关联表"""
    __tablename__ = "role_permissions"
    
    role = Column(Enum(Role), nullable=False)
    permission_id = Column(Integer, ForeignKey("permissions.id"), nullable=False)