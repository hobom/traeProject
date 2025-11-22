from fastapi import APIRouter, Depends, HTTPException, Query, BackgroundTasks
from sqlalchemy.orm import Session
from typing import List, Optional, Dict, Any
import logging
from datetime import datetime

from core.database import get_db
from models.inference import InferenceTask, InferenceResult, TaskStatus, TaskPriority, TaskType
from models.user import User
from models.model import Model
from models.stream import Stream
from schemas.inference import (
    InferenceTaskCreate, 
    InferenceTaskUpdate, 
    InferenceTaskResponse,
    InferenceResultResponse,
    InferenceTaskStatistics,
    TaskControlRequest,
    TaskPerformanceResponse
)
from api.dependencies import get_current_user, require_permission
from services.inference.task_service import TaskService
from core.celery import app as celery_app

router = APIRouter()
logger = logging.getLogger(__name__)
task_service = TaskService()


@router.post("/tasks", response_model=InferenceTaskResponse, tags=["inference"])
async def create_inference_task(
    task_data: InferenceTaskCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """创建新的推理任务"""
    try:
        # 验证模型是否存在
        model = db.query(Model).filter(Model.id == task_data.model_id).first()
        if not model:
            raise HTTPException(status_code=404, detail="Model not found")
        
        # 验证模型状态
        if model.status != "ACTIVE":
            raise HTTPException(status_code=400, detail="Model is not active")
        
        # 验证流是否存在
        stream = db.query(Stream).filter(Stream.id == task_data.stream_id).first()
        if not stream:
            raise HTTPException(status_code=404, detail="Stream not found")
        
        # 创建任务
        task = InferenceTask(
            name=task_data.name,
            description=task_data.description,
            task_type=task_data.task_type,
            model_id=task_data.model_id,
            stream_id=task_data.stream_id,
            status=TaskStatus.CREATED,
            priority=task_data.priority,
            batch_size=task_data.batch_size,
            inference_frequency=task_data.inference_frequency,
            save_results=task_data.save_results,
            push_to_mqtt=task_data.push_to_mqtt,
            mqtt_topic=task_data.mqtt_topic,
            creator_id=current_user.id
        )
        
        db.add(task)
        db.commit()
        db.refresh(task)
        
        return InferenceTaskResponse.model_validate(task)
        
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        logger.error(f"Error creating inference task: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to create inference task: {str(e)}")


@router.get("/tasks", response_model=List[InferenceTaskResponse], tags=["inference"])
async def list_inference_tasks(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=100),
    status: Optional[str] = Query(None, description="Filter by task status"),
    task_type: Optional[str] = Query(None, description="Filter by task type"),
    model_id: Optional[int] = Query(None, description="Filter by model ID"),
    stream_id: Optional[int] = Query(None, description="Filter by stream ID"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """获取推理任务列表"""
    query = db.query(InferenceTask)
    
    if status:
        query = query.filter(InferenceTask.status == status)
    
    if task_type:
        query = query.filter(InferenceTask.task_type == task_type)
    
    if model_id:
        query = query.filter(InferenceTask.model_id == model_id)
    
    if stream_id:
        query = query.filter(InferenceTask.stream_id == stream_id)
    
    # 按权限过滤（如果不是超级管理员，只能看到自己创建的任务）
    if not current_user.is_superuser:
        query = query.filter(InferenceTask.creator_id == current_user.id)
    
    tasks = query.offset(skip).limit(limit).all()
    return [InferenceTaskResponse.model_validate(task) for task in tasks]


@router.get("/tasks/{task_id}", response_model=InferenceTaskResponse, tags=["inference"])
async def get_inference_task(
    task_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """获取推理任务详情"""
    task = db.query(InferenceTask).filter(InferenceTask.id == task_id).first()
    
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    
    # 权限检查
    if not current_user.is_superuser and task.creator_id != current_user.id:
        raise HTTPException(status_code=403, detail="Access denied")
    
    return InferenceTaskResponse.model_validate(task)


@router.put("/tasks/{task_id}", response_model=InferenceTaskResponse, tags=["inference"])
async def update_inference_task(
    task_id: int,
    task_data: InferenceTaskUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """更新推理任务信息"""
    task = db.query(InferenceTask).filter(InferenceTask.id == task_id).first()
    
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    
    # 权限检查
    if not current_user.is_superuser and task.creator_id != current_user.id:
        raise HTTPException(status_code=403, detail="Access denied")
    
    # 如果任务正在运行，不允许修改某些字段
    if task.status in [TaskStatus.RUNNING, TaskStatus.PAUSED]:
        if any(field in task_data.model_dump(exclude_unset=True) 
               for field in ['model_id', 'stream_id', 'task_type']):
            raise HTTPException(status_code=400, 
                               detail="Cannot modify model_id, stream_id, or task_type while task is running")
    
    # 更新字段
    update_data = task_data.model_dump(exclude_unset=True)
    
    # 处理状态变更
    if "status" in update_data:
        new_status = update_data.pop("status")
        await task_service.update_task_status(db, task, new_status)
    
    # 更新其他字段
    for field, value in update_data.items():
        setattr(task, field, value)
    
    db.commit()
    db.refresh(task)
    return InferenceTaskResponse.model_validate(task)


@router.delete("/tasks/{task_id}", status_code=204, tags=["inference"])
async def delete_inference_task(
    task_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """删除推理任务"""
    task = db.query(InferenceTask).filter(InferenceTask.id == task_id).first()
    
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    
    # 权限检查
    if not current_user.is_superuser and task.creator_id != current_user.id:
        raise HTTPException(status_code=403, detail="Access denied")
    
    # 如果任务正在运行，先停止它
    if task.status == TaskStatus.RUNNING:
        await task_service.stop_task(db, task)
    
    # 删除相关的推理结果
    db.query(InferenceResult).filter(InferenceResult.task_id == task_id).delete()
    
    # 删除任务
    db.delete(task)
    db.commit()
    
    return None


@router.post("/tasks/{task_id}/control", response_model=Dict[str, Any], tags=["inference"])
async def control_task(
    task_id: int,
    control_request: TaskControlRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """控制推理任务（启动、暂停、恢复、停止）"""
    task = db.query(InferenceTask).filter(InferenceTask.id == task_id).first()
    
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    
    # 权限检查
    if not current_user.is_superuser and task.creator_id != current_user.id:
        raise HTTPException(status_code=403, detail="Access denied")
    
    try:
        if control_request.action == "start":
            # 验证模型和流状态
            model = db.query(Model).filter(Model.id == task.model_id).first()
            if not model or model.status != "ACTIVE":
                raise HTTPException(status_code=400, detail="Model is not active")
            
            stream = db.query(Stream).filter(Stream.id == task.stream_id).first()
            if not stream or stream.status != "ONLINE":
                raise HTTPException(status_code=400, detail="Stream is not online")
            
            # 启动任务
            success = await task_service.start_task(db, task)
            if success:
                return {"message": "Task started successfully"}
            else:
                raise HTTPException(status_code=500, detail="Failed to start task")
        
        elif control_request.action == "pause":
            # 暂停任务
            success = await task_service.pause_task(db, task)
            if success:
                return {"message": "Task paused successfully"}
            else:
                raise HTTPException(status_code=500, detail="Failed to pause task")
        
        elif control_request.action == "resume":
            # 恢复任务
            success = await task_service.resume_task(db, task)
            if success:
                return {"message": "Task resumed successfully"}
            else:
                raise HTTPException(status_code=500, detail="Failed to resume task")
        
        elif control_request.action == "stop":
            # 停止任务
            success = await task_service.stop_task(db, task)
            if success:
                return {"message": "Task stopped successfully"}
            else:
                raise HTTPException(status_code=500, detail="Failed to stop task")
        
        else:
            raise HTTPException(status_code=400, detail=f"Invalid action: {control_request.action}")
            
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error controlling task {task_id}: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to control task: {str(e)}")


@router.get("/tasks/{task_id}/results", response_model=List[InferenceResultResponse], tags=["inference"])
async def get_inference_results(
    task_id: int,
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=100),
    start_time: Optional[datetime] = Query(None, description="Filter by start time"),
    end_time: Optional[datetime] = Query(None, description="Filter by end time"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """获取推理结果列表"""
    # 先验证任务存在且有权限访问
    task = db.query(InferenceTask).filter(InferenceTask.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    
    if not current_user.is_superuser and task.creator_id != current_user.id:
        raise HTTPException(status_code=403, detail="Access denied")
    
    # 查询结果
    query = db.query(InferenceResult).filter(InferenceResult.task_id == task_id)
    
    if start_time:
        query = query.filter(InferenceResult.timestamp >= start_time)
    
    if end_time:
        query = query.filter(InferenceResult.timestamp <= end_time)
    
    # 按时间降序排序，获取最新的结果
    results = query.order_by(InferenceResult.timestamp.desc()).offset(skip).limit(limit).all()
    
    return [InferenceResultResponse.model_validate(result) for result in results]


@router.get("/tasks/{task_id}/statistics", response_model=InferenceTaskStatistics, tags=["inference"])
async def get_task_statistics(
    task_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """获取任务统计信息"""
    # 先验证任务存在且有权限访问
    task = db.query(InferenceTask).filter(InferenceTask.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    
    if not current_user.is_superuser and task.creator_id != current_user.id:
        raise HTTPException(status_code=403, detail="Access denied")
    
    # 获取结果统计
    total_results = db.query(InferenceResult).filter(InferenceResult.task_id == task_id).count()
    
    # 计算平均FPS和推理时间
    avg_stats = db.query(
        func.avg(InferenceTask.fps).label('avg_fps'),
        func.avg(InferenceTask.avg_inference_time_ms).label('avg_inference_time')
    ).filter(InferenceTask.id == task_id).first()
    
    stats = InferenceTaskStatistics(
        task_id=task_id,
        total_frames_processed=task.current_frame or 0,
        success_frames=total_results,
        failed_frames=(task.current_frame or 0) - total_results,
        avg_fps=avg_stats.avg_fps or 0.0,
        avg_inference_time_ms=avg_stats.avg_inference_time or 0.0,
        current_status=task.status,
        active_since=task.started_at
    )
    
    return stats


@router.get("/tasks/{task_id}/performance", response_model=TaskPerformanceResponse, tags=["inference"])
async def get_task_performance(
    task_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """获取任务性能指标"""
    # 先验证任务存在且有权限访问
    task = db.query(InferenceTask).filter(InferenceTask.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    
    if not current_user.is_superuser and task.creator_id != current_user.id:
        raise HTTPException(status_code=403, detail="Access denied")
    
    # 获取性能指标（这里是简化实现，实际项目中可能需要从监控系统获取）
    performance_data = await task_service.get_task_performance(task_id)
    
    return TaskPerformanceResponse(**performance_data)


# 添加必要的导入
from sqlalchemy import func