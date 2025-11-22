from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from typing import List, Optional
from datetime import datetime, timedelta
import secrets

from core.database import get_db
from models.user import User, ApiKey, Permission, RolePermission, Role
from schemas.user import (
    UserResponse, UserCreate, UserUpdate, UserListResponse,
    ApiKeyResponse, ApiKeyCreate,
    PermissionResponse, PermissionCreate,
    RolePermissionResponse, RolePermissionCreate, RolePermissionList,
    PasswordChange, UserProfileUpdate, UserProfileResponse
)
from routes.auth import get_current_active_user, check_permissions, get_password_hash, verify_password

# 创建路由器
user_router = APIRouter()


@user_router.get("/", response_model=UserListResponse)
def get_users(
    page: int = Query(1, ge=1, description="页码"),
    size: int = Query(10, ge=1, le=100, description="每页数量"),
    username: Optional[str] = Query(None, description="用户名搜索"),
    role: Optional[Role] = Query(None, description="角色筛选"),
    is_active: Optional[bool] = Query(None, description="活跃状态筛选"),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """获取用户列表（需要管理员权限）"""
    check_permissions(current_user, Role.ADMIN)
    
    query = db.query(User)
    
    if username:
        query = query.filter(User.username.ilike(f"%{username}%"))
    if role:
        query = query.filter(User.role == role)
    if is_active is not None:
        query = query.filter(User.is_active == is_active)
    
    total = query.count()
    users = query.offset((page - 1) * size).limit(size).all()
    
    return UserListResponse(
        users=[UserResponse.from_orm(user) for user in users],
        total=total,
        page=page,
        size=size
    )


@user_router.post("/", response_model=UserResponse)
def create_user(
    user_create: UserCreate,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """创建新用户（需要管理员权限）"""
    check_permissions(current_user, Role.ADMIN)
    
    # 检查用户名是否已存在
    if db.query(User).filter(User.username == user_create.username).first():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="用户名已存在"
        )
    
    # 检查邮箱是否已存在
    if db.query(User).filter(User.email == user_create.email).first():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="邮箱已被注册"
        )
    
    # 创建新用户
    hashed_password = get_password_hash(user_create.password)
    db_user = User(
        username=user_create.username,
        email=user_create.email,
        password_hash=hashed_password,
        full_name=user_create.full_name,
        role=user_create.role or Role.VIEWER,
        is_active=user_create.is_active
    )
    
    db.add(db_user)
    db.commit()
    db.refresh(db_user)
    
    return UserResponse.from_orm(db_user)


@user_router.get("/{user_id}", response_model=UserResponse)
def get_user(
    user_id: int,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """获取用户详情"""
    # 普通用户只能查看自己的信息，管理员可以查看所有用户
    if current_user.role.value not in [Role.ADMIN.value, Role.SUPER_ADMIN.value] and current_user.id != user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="无权查看此用户信息"
        )
    
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="用户不存在"
        )
    
    return UserResponse.from_orm(user)


@user_router.put("/{user_id}", response_model=UserResponse)
def update_user(
    user_id: int,
    user_update: UserUpdate,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """更新用户信息"""
    # 普通用户只能更新自己的信息，管理员可以更新所有用户
    if current_user.role.value not in [Role.ADMIN.value, Role.SUPER_ADMIN.value] and current_user.id != user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="无权更新此用户信息"
        )
    
    # 非超级管理员不能修改其他管理员和超级管理员
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="用户不存在"
        )
    
    if (current_user.role.value != Role.SUPER_ADMIN.value and 
        user.role.value in [Role.ADMIN.value, Role.SUPER_ADMIN.value] and 
        current_user.id != user_id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="无权修改管理员账户"
        )
    
    # 更新用户信息
    update_data = user_update.dict(exclude_unset=True)
    
    # 如果包含密码，则加密
    if "password" in update_data:
        update_data["password_hash"] = get_password_hash(update_data.pop("password"))
    
    # 如果是更新邮箱，检查是否重复
    if "email" in update_data:
        existing_user = db.query(User).filter(User.email == update_data["email"], User.id != user_id).first()
        if existing_user:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="邮箱已被注册"
            )
    
    # 非超级管理员不能修改角色
    if ("role" in update_data and 
        current_user.role.value != Role.SUPER_ADMIN.value):
        update_data.pop("role")
    
    for field, value in update_data.items():
        setattr(user, field, value)
    
    db.commit()
    db.refresh(user)
    
    return UserResponse.from_orm(user)


@user_router.delete("/{user_id}")
def delete_user(
    user_id: int,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """删除用户（需要管理员权限）"""
    check_permissions(current_user, Role.ADMIN)
    
    # 不能删除自己
    if current_user.id == user_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="不能删除当前登录用户"
        )
    
    # 非超级管理员不能删除管理员
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="用户不存在"
        )
    
    if (current_user.role.value != Role.SUPER_ADMIN.value and 
        user.role.value in [Role.ADMIN.value, Role.SUPER_ADMIN.value]):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="无权删除管理员账户"
        )
    
    db.delete(user)
    db.commit()
    
    return {"message": "用户删除成功"}


@user_router.post("/{user_id}/api-keys", response_model=ApiKeyResponse)
def create_api_key(
    user_id: int,
    api_key_create: ApiKeyCreate,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """创建API密钥"""
    # 普通用户只能为自己创建，管理员可以为任何用户创建
    if current_user.role.value not in [Role.ADMIN.value, Role.SUPER_ADMIN.value] and current_user.id != user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="无权为此用户创建API密钥"
        )
    
    # 检查用户是否存在
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="用户不存在"
        )
    
    # 生成API密钥
    api_key = secrets.token_urlsafe(32)
    api_key_hash = get_password_hash(api_key)
    
    # 创建API密钥记录
    db_api_key = ApiKey(
        user_id=user_id,
        name=api_key_create.name,
        api_key_hash=api_key_hash,
        expires_at=api_key_create.expires_at
    )
    
    db.add(db_api_key)
    db.commit()
    db.refresh(db_api_key)
    
    # 构建响应，包含原始API密钥（只在创建时返回）
    response = ApiKeyResponse.from_orm(db_api_key)
    response.api_key = api_key
    
    return response


@user_router.get("/{user_id}/api-keys", response_model=List[ApiKeyResponse])
def get_api_keys(
    user_id: int,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """获取用户的API密钥列表"""
    # 普通用户只能查看自己的，管理员可以查看所有用户的
    if current_user.role.value not in [Role.ADMIN.value, Role.SUPER_ADMIN.value] and current_user.id != user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="无权查看此用户的API密钥"
        )
    
    api_keys = db.query(ApiKey).filter(ApiKey.user_id == user_id).all()
    return [ApiKeyResponse.from_orm(key) for key in api_keys]


@user_router.delete("/{user_id}/api-keys/{api_key_id}")
def delete_api_key(
    user_id: int,
    api_key_id: int,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """删除API密钥"""
    # 普通用户只能删除自己的，管理员可以删除所有用户的
    if current_user.role.value not in [Role.ADMIN.value, Role.SUPER_ADMIN.value] and current_user.id != user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="无权删除此API密钥"
        )
    
    api_key = db.query(ApiKey).filter(
        ApiKey.id == api_key_id,
        ApiKey.user_id == user_id
    ).first()
    
    if not api_key:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="API密钥不存在"
        )
    
    db.delete(api_key)
    db.commit()
    
    return {"message": "API密钥删除成功"}


@user_router.put("/{user_id}/api-keys/{api_key_id}/active")
def toggle_api_key_active(
    user_id: int,
    api_key_id: int,
    is_active: bool,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """启用/禁用API密钥"""
    # 普通用户只能管理自己的，管理员可以管理所有用户的
    if current_user.role.value not in [Role.ADMIN.value, Role.SUPER_ADMIN.value] and current_user.id != user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="无权管理此API密钥"
        )
    
    api_key = db.query(ApiKey).filter(
        ApiKey.id == api_key_id,
        ApiKey.user_id == user_id
    ).first()
    
    if not api_key:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="API密钥不存在"
        )
    
    api_key.is_active = is_active
    db.commit()
    
    return {"message": f"API密钥已{'启用' if is_active else '禁用'}"}


# 权限管理相关路由
@user_router.get("/permissions/list", response_model=List[PermissionResponse])
def get_permissions(
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """获取所有权限列表"""
    check_permissions(current_user, Role.ADMIN)
    
    permissions = db.query(Permission).all()
    return [PermissionResponse.from_orm(p) for p in permissions]


@user_router.post("/permissions", response_model=PermissionResponse)
def create_permission(
    permission_create: PermissionCreate,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """创建新权限（需要超级管理员权限）"""
    check_permissions(current_user, Role.SUPER_ADMIN)
    
    # 检查权限是否已存在
    existing = db.query(Permission).filter(
        Permission.resource_type == permission_create.resource_type,
        Permission.action == permission_create.action
    ).first()
    
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="该资源类型和操作的权限已存在"
        )
    
    db_permission = Permission(**permission_create.dict())
    db.add(db_permission)
    db.commit()
    db.refresh(db_permission)
    
    return PermissionResponse.from_orm(db_permission)


@user_router.get("/roles/{role}/permissions", response_model=RolePermissionList)
def get_role_permissions(
    role: Role,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """获取角色的权限列表"""
    check_permissions(current_user, Role.ADMIN)
    
    role_permissions = db.query(RolePermission).filter(RolePermission.role == role).all()
    permission_ids = [rp.permission_id for rp in role_permissions]
    permissions = db.query(Permission).filter(Permission.id.in_(permission_ids)).all()
    
    return RolePermissionList(
        role=role,
        permissions=[PermissionResponse.from_orm(p) for p in permissions]
    )


@user_router.post("/role-permissions", response_model=RolePermissionResponse)
def assign_permission_to_role(
    role_permission_create: RolePermissionCreate,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """为角色分配权限（需要超级管理员权限）"""
    check_permissions(current_user, Role.SUPER_ADMIN)
    
    # 检查权限是否存在
    permission = db.query(Permission).filter(
        Permission.id == role_permission_create.permission_id
    ).first()
    
    if not permission:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="权限不存在"
        )
    
    # 检查是否已存在该角色和权限的关联
    existing = db.query(RolePermission).filter(
        RolePermission.role == role_permission_create.role,
        RolePermission.permission_id == role_permission_create.permission_id
    ).first()
    
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="该角色已拥有此权限"
        )
    
    db_role_permission = RolePermission(**role_permission_create.dict())
    db.add(db_role_permission)
    db.commit()
    db.refresh(db_role_permission)
    
    return RolePermissionResponse(
        role=db_role_permission.role,
        permission_id=db_role_permission.permission_id,
        permission=PermissionResponse.from_orm(permission)
    )


@user_router.delete("/role-permissions/{role}/{permission_id}")
def remove_permission_from_role(
    role: Role,
    permission_id: int,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """从角色中移除权限（需要超级管理员权限）"""
    check_permissions(current_user, Role.SUPER_ADMIN)
    
    role_permission = db.query(RolePermission).filter(
        RolePermission.role == role,
        RolePermission.permission_id == permission_id
    ).first()
    
    if not role_permission:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="该角色没有此权限"
        )
    
    db.delete(role_permission)
    db.commit()
    
    return {"message": "权限移除成功"}


# 用户个人资料和密码管理
@user_router.get("/profile/me", response_model=UserProfileResponse)
def get_my_profile(
    current_user: User = Depends(get_current_active_user)
):
    """获取当前用户个人资料"""
    return UserProfileResponse.from_orm(current_user)


@user_router.put("/profile/me", response_model=UserProfileResponse)
def update_my_profile(
    profile_update: UserProfileUpdate,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """更新当前用户个人资料"""
    update_data = profile_update.dict(exclude_unset=True)
    
    # 如果是更新邮箱，检查是否重复
    if "email" in update_data:
        existing_user = db.query(User).filter(
            User.email == update_data["email"], 
            User.id != current_user.id
        ).first()
        if existing_user:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="邮箱已被注册"
            )
    
    for field, value in update_data.items():
        setattr(current_user, field, value)
    
    db.commit()
    db.refresh(current_user)
    
    return UserProfileResponse.from_orm(current_user)


@user_router.post("/profile/change-password")
def change_password(
    password_change: PasswordChange,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """修改密码"""
    # 验证旧密码
    if not verify_password(password_change.old_password, current_user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="原密码错误"
        )
    
    # 设置新密码
    current_user.password_hash = get_password_hash(password_change.new_password)
    db.commit()
    
    return {"message": "密码修改成功"}