from pydantic import BaseModel, EmailStr, Optional
from models.user import Role


class Token(BaseModel):
    """令牌响应模型"""
    access_token: str
    token_type: str
    user_id: Optional[int] = None
    username: Optional[str] = None
    role: Optional[str] = None


class TokenData(BaseModel):
    """令牌数据模型"""
    username: Optional[str] = None


class UserCreate(BaseModel):
    """用户创建模型"""
    username: str
    email: EmailStr
    password: str
    full_name: Optional[str] = None
    role: Optional[Role] = None


class UserLogin(BaseModel):
    """用户登录模型"""
    username: str
    password: str


class UserUpdate(BaseModel):
    """用户更新模型"""
    email: Optional[EmailStr] = None
    full_name: Optional[str] = None
    password: Optional[str] = None