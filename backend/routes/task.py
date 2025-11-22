"""任务管理路由模块"""
import logging
from typing import List, Dict, Any, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, BackgroundTasks
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from core.config import settings
from core.celery_config import get_task_status, get_full_task_info, purge_queue
from core.database import get_db
from routes.auth import get_current_active_user, get_current_active_admin
from models.user import User
from models.task import Task as TaskModel
from schemas.task import TaskStatusResponse, TaskInfoResponse, TaskListResponse

# 创建路由器
task_router = APIRouter()
logger = logging.getLogger(__name__)


@task_router.get("/status/{task_id}", response_model=TaskStatusResponse)
async def get_task_status_api(
    task_id: str,
    current_user: User = Depends(get_current_active_user)
) -> TaskStatusResponse:
    """获取任务状态
    
    Args:
        task_id: 任务ID
        current_user: 当前活动用户
        
    Returns:
        任务状态响应
    """
    try:
        # 获取任务状态
        status = get_task_status(task_id)
        
        # 转换为响应格式
        return TaskStatusResponse(
            task_id=task_id,
            status=status.get("status"),
            result=status.get("result"),
            error=status.get("error"),
            traceback=status.get("traceback"),
            created_at=status.get("created_at"),
            completed_at=status.get("completed_at")
        )
    except Exception as e:
        logger.error(f"获取任务状态失败: {str(e)}")
        raise HTTPException(status_code=500, detail=f"获取任务状态失败: {str(e)}")


@task_router.get("/info/{task_id}", response_model=TaskInfoResponse)
async def get_task_info_api(
    task_id: str,
    current_user: User = Depends(get_current_active_user)
) -> TaskInfoResponse:
    """获取完整的任务信息（包括进度）
    
    Args:
        task_id: 任务ID
        current_user: 当前活动用户
        
    Returns:
        任务完整信息响应
    """
    try:
        # 获取完整任务信息
        info = get_full_task_info(task_id)
        
        # 转换为响应格式
        return TaskInfoResponse(
            task_id=task_id,
            status=info.get("status"),
            result=info.get("result"),
            error=info.get("error"),
            traceback=info.get("traceback"),
            progress=info.get("progress", 0),
            progress_metadata=info.get("progress_metadata", {}),
            created_at=info.get("created_at"),
            completed_at=info.get("completed_at"),
            progress_updated_at=info.get("progress_updated_at")
        )
    except Exception as e:
        logger.error(f"获取任务信息失败: {str(e)}")
        raise HTTPException(status_code=500, detail=f"获取任务信息失败: {str(e)}")


@task_router.get("/list", response_model=TaskListResponse)
async def get_user_tasks_api(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    status: Optional[str] = Query(None, description="筛选特定状态的任务"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
) -> TaskListResponse:
    """获取当前用户的任务列表
    
    Args:
        skip: 跳过的记录数
        limit: 返回的最大记录数
        status: 任务状态筛选（可选）
        db: 数据库会话
        current_user: 当前活动用户
        
    Returns:
        任务列表响应
    """
    try:
        # 构建查询
        query = db.query(TaskModel).filter(TaskModel.user_id == current_user.id)
        
        # 添加状态筛选
        if status:
            query = query.filter(TaskModel.status == status)
        
        # 获取总数
        total = query.count()
        
        # 获取分页数据
        tasks = query.order_by(TaskModel.created_at.desc()).offset(skip).limit(limit).all()
        
        # 构建任务信息列表
        task_list = []
        for task in tasks:
            # 获取详细信息（包括进度）
            task_info = get_full_task_info(task.task_id)
            
            task_list.append({
                "id": task.id,
                "task_id": task.task_id,
                "name": task.name,
                "type": task.type,
                "status": task_info.get("status", task.status),
                "progress": task_info.get("progress", 0),
                "created_at": task.created_at,
                "completed_at": task_info.get("completed_at", task.completed_at),
                "model_id": task.model_id,
                "video_source_id": task.video_source_id
            })
        
        return TaskListResponse(
            total=total,
            items=task_list,
            skip=skip,
            limit=limit
        )
    except Exception as e:
        logger.error(f"获取任务列表失败: {str(e)}")
        raise HTTPException(status_code=500, detail=f"获取任务列表失败: {str(e)}")


@task_router.get("/admin/list", response_model=TaskListResponse)
async def get_all_tasks_api(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    status: Optional[str] = Query(None, description="筛选特定状态的任务"),
    user_id: Optional[int] = Query(None, description="筛选特定用户的任务"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_admin)
) -> TaskListResponse:
    """获取所有任务列表（管理员权限）
    
    Args:
        skip: 跳过的记录数
        limit: 返回的最大记录数
        status: 任务状态筛选（可选）
        user_id: 用户ID筛选（可选）
        db: 数据库会话
        current_user: 当前活动管理员
        
    Returns:
        任务列表响应
    """
    try:
        # 构建查询
        query = db.query(TaskModel)
        
        # 添加筛选条件
        if status:
            query = query.filter(TaskModel.status == status)
        if user_id:
            query = query.filter(TaskModel.user_id == user_id)
        
        # 获取总数
        total = query.count()
        
        # 获取分页数据
        tasks = query.order_by(TaskModel.created_at.desc()).offset(skip).limit(limit).all()
        
        # 构建任务信息列表
        task_list = []
        for task in tasks:
            # 获取详细信息（包括进度）
            task_info = get_full_task_info(task.task_id)
            
            task_list.append({
                "id": task.id,
                "task_id": task.task_id,
                "name": task.name,
                "type": task.type,
                "status": task_info.get("status", task.status),
                "progress": task_info.get("progress", 0),
                "created_at": task.created_at,
                "completed_at": task_info.get("completed_at", task.completed_at),
                "model_id": task.model_id,
                "video_source_id": task.video_source_id,
                "user_id": task.user_id
            })
        
        return TaskListResponse(
            total=total,
            items=task_list,
            skip=skip,
            limit=limit
        )
    except Exception as e:
        logger.error(f"获取所有任务列表失败: {str(e)}")
        raise HTTPException(status_code=500, detail=f"获取所有任务列表失败: {str(e)}")


@task_router.post("/cancel/{task_id}", response_model=Dict[str, str])
async def cancel_task_api(
    task_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
) -> Dict[str, str]:
    """取消任务
    
    Args:
        task_id: 任务ID
        db: 数据库会话
        current_user: 当前活动用户
        
    Returns:
        操作结果
    """
    try:
        # 验证任务归属
        task = db.query(TaskModel).filter(
            TaskModel.task_id == task_id,
            TaskModel.user_id == current_user.id
        ).first()
        
        if not task:
            raise HTTPException(status_code=404, detail="任务不存在或无权限")
        
        # 从Celery获取任务
        from celery.result import AsyncResult
        from core.celery_config import celery_app
        
        async_result = AsyncResult(task_id, app=celery_app)
        
        # 尝试取消任务
        if async_result.state not in ['SUCCESS', 'FAILURE', 'REVOKED']:
            # 终止任务并立即生效
            async_result.revoke(terminate=True, signal='SIGTERM')
            
            # 更新数据库状态
            task.status = "REVOKED"
            db.commit()
            
            logger.info(f"任务 {task_id} 已取消")
            return {"message": f"任务 {task_id} 已成功取消"}
        else:
            return {"message": f"任务 {task_id} 已经结束或无法取消"}
            
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"取消任务失败: {str(e)}")
        raise HTTPException(status_code=500, detail=f"取消任务失败: {str(e)}")


@task_router.delete("/cleanup", response_model=Dict[str, Any])
async def cleanup_tasks_api(
    days: int = Query(7, ge=1, le=365, description="清理多少天前的已完成任务"),
    background_tasks: BackgroundTasks = BackgroundTasks(),
    current_user: User = Depends(get_current_active_user)
) -> Dict[str, Any]:
    """清理过期任务（异步执行）
    
    Args:
        days: 清理多少天前的已完成任务
        background_tasks: 后台任务
        current_user: 当前活动用户
        
    Returns:
        操作结果
    """
    try:
        # 异步执行清理任务
        from tasks.cleanup import cleanup_user_old_tasks
        result = cleanup_user_old_tasks.delay(user_id=current_user.id, days=days)
        
        logger.info(f"开始异步清理用户 {current_user.id} {days} 天前的任务，任务ID: {result.id}")
        
        return {
            "message": "任务清理已异步开始",
            "task_id": result.id,
            "description": f"将清理 {days} 天前的已完成任务"
        }
    except Exception as e:
        logger.error(f"启动任务清理失败: {str(e)}")
        raise HTTPException(status_code=500, detail=f"启动任务清理失败: {str(e)}")


@task_router.post("/admin/purge-queue", response_model=Dict[str, int])
async def purge_queue_api(
    queue_name: str = Query("default", description="要清空的队列名称"),
    current_user: User = Depends(get_current_active_admin)
) -> Dict[str, int]:
    """清空指定队列中的所有任务（管理员权限）
    
    Args:
        queue_name: 队列名称
        current_user: 当前活动管理员
        
    Returns:
        清理结果
    """
    try:
        result = purge_queue(queue_name)
        logger.info(f"管理员 {current_user.username} 清空了队列 {queue_name}")
        return result
    except Exception as e:
        logger.error(f"清空队列失败: {str(e)}")
        raise HTTPException(status_code=500, detail=f"清空队列失败: {str(e)}")


@task_router.get("/stats/summary", response_model=Dict[str, Any])
async def get_tasks_summary_api(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
) -> Dict[str, Any]:
    """获取用户任务统计摘要
    
    Args:
        db: 数据库会话
        current_user: 当前活动用户
        
    Returns:
        任务统计信息
    """
    try:
        # 计算各状态任务数量
        from sqlalchemy import func
        
        status_counts = db.query(
            TaskModel.status,
            func.count(TaskModel.id).label('count')
        ).filter(
            TaskModel.user_id == current_user.id
        ).group_by(TaskModel.status).all()
        
        # 转换为字典格式
        counts_dict = {item.status: item.count for item in status_counts}
        
        # 获取总任务数
        total_tasks = db.query(func.count(TaskModel.id)).filter(
            TaskModel.user_id == current_user.id
        ).scalar()
        
        # 获取最近任务
        recent_tasks = db.query(TaskModel).filter(
            TaskModel.user_id == current_user.id
        ).order_by(TaskModel.created_at.desc()).limit(5).all()
        
        return {
            "total_tasks": total_tasks,
            "status_counts": counts_dict,
            "recent_tasks": [
                {
                    "task_id": task.task_id,
                    "name": task.name,
                    "type": task.type,
                    "status": task.status,
                    "created_at": task.created_at
                }
                for task in recent_tasks
            ]
        }
    except Exception as e:
        logger.error(f"获取任务统计失败: {str(e)}")
        raise HTTPException(status_code=500, detail=f"获取任务统计失败: {str(e)}")


# 注册路由到应用
@task_router.on_event("startup")
async def startup_event():
    logger.info("任务管理路由模块已启动")

@task_router.on_event("shutdown")
async def shutdown_event():
    logger.info("任务管理路由模块已关闭")