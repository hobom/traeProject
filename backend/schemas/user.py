from pydantic import BaseModel, EmailStr, Optional
from typing import List, Dict
from datetime import datetime
from models.user import Role


class UserBase(BaseModel):
    """用户基础模型"""
    username: str
    email: EmailStr
    full_name: Optional[str] = None
    role: Optional[Role] = None
    is_active: Optional[bool] = True


class UserCreate(UserBase):
    """用户创建模型"""
    password: str


class UserUpdate(BaseModel):
    """用户更新模型"""
    email: Optional[EmailStr] = None
    full_name: Optional[str] = None
    password: Optional[str] = None
    role: Optional[Role] = None
    is_active: Optional[bool] = None


class UserResponse(UserBase):
    """用户响应模型"""
    id: int
    is_verified: bool
    last_login: Optional[float] = None
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True


class UserListResponse(BaseModel):
    """用户列表响应模型"""
    users: List[UserResponse]
    total: int
    page: int
    size: int


class ApiKeyBase(BaseModel):
    """API密钥基础模型"""
    name: str
    expires_at: Optional[float] = None


class ApiKeyCreate(ApiKeyBase):
    """API密钥创建模型"""
    pass


class ApiKeyResponse(ApiKeyBase):
    """API密钥响应模型"""
    id: int
    user_id: int
    api_key: Optional[str] = None  # 只在创建时返回
    is_active: bool
    created_at: datetime
    last_used: Optional[float] = None
    
    class Config:
        from_attributes = True


class PermissionBase(BaseModel):
    """权限基础模型"""
    name: str
    description: Optional[str] = None
    resource_type: str
    action: str


class PermissionCreate(PermissionBase):
    """权限创建模型"""
    pass


class PermissionResponse(PermissionBase):
    """权限响应模型"""
    id: int
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True


class RolePermissionCreate(BaseModel):
    """角色-权限关联创建模型"""
    role: Role
    permission_id: int


class RolePermissionResponse(BaseModel):
    """角色-权限关联响应模型"""
    role: Role
    permission_id: int
    permission: PermissionResponse
    
    class Config:
        from_attributes = True


class RolePermissionList(BaseModel):
    """角色权限列表响应模型"""
    role: Role
    permissions: List[PermissionResponse]


class PasswordChange(BaseModel):
    """密码修改模型"""
    old_password: str
    new_password: str


class UserProfileUpdate(BaseModel):
    """用户个人资料更新模型"""
    full_name: Optional[str] = None
    email: Optional[EmailStr] = None
    

class UserProfileResponse(BaseModel):
    """用户个人资料响应模型"""
    id: int
    username: str
    email: EmailStr
    full_name: Optional[str] = None
    role: Role
    last_login: Optional[float] = None
    created_at: datetime
    
    class Config:
        from_attributes = True