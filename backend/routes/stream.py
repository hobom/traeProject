from fastapi import APIRouter, Depends, HTTPException, Query, UploadFile, File
from sqlalchemy.orm import Session
from typing import List, Optional
import logging
import os
import subprocess
import threading
import time
from datetime import datetime

from core.database import get_db
from models.stream import Stream, StreamStatus, StreamType
from models.user import User
from schemas.stream import StreamCreate, StreamUpdate, StreamResponse
from api.dependencies import get_current_user, require_permission
from services.stream.stream_service import StreamService

router = APIRouter()
logger = logging.getLogger(__name__)
stream_service = StreamService()


@router.post("/", response_model=StreamResponse, tags=["streams"])
async def create_stream(
    stream_data: StreamCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """创建新的视频流"""
    try:
        # 创建流记录
        stream = Stream(
            name=stream_data.name,
            description=stream_data.description,
            stream_type=stream_data.stream_type,
            url=stream_data.url,
            username=stream_data.username,
            password=stream_data.password,
            status=StreamStatus.OFFLINE,
            frame_rate=stream_data.frame_rate or 30,
            resolution_width=stream_data.resolution_width or 1280,
            resolution_height=stream_data.resolution_height or 720,
            buffer_size=stream_data.buffer_size or 10,
            is_recording=stream_data.is_recording or False,
            recording_duration=stream_data.recording_duration or 3600,
            creator_id=current_user.id
        )
        
        db.add(stream)
        db.commit()
        db.refresh(stream)
        
        # 验证流地址并启动拉流
        if stream_data.auto_start:
            success = await stream_service.start_stream(stream.id)
            if success:
                stream.status = StreamStatus.ONLINE
                db.commit()
                db.refresh(stream)
        
        return StreamResponse.model_validate(stream)
        
    except Exception as e:
        db.rollback()
        logger.error(f"Error creating stream: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to create stream: {str(e)}")


@router.get("/", response_model=List[StreamResponse], tags=["streams"])
async def list_streams(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=100),
    status: Optional[str] = Query(None, description="Filter by stream status"),
    stream_type: Optional[str] = Query(None, description="Filter by stream type"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """获取视频流列表"""
    query = db.query(Stream)
    
    if status:
        query = query.filter(Stream.status == status)
    
    if stream_type:
        query = query.filter(Stream.stream_type == stream_type)
    
    # 按权限过滤（如果不是超级管理员，只能看到自己创建的流）
    if not current_user.is_superuser:
        query = query.filter(Stream.creator_id == current_user.id)
    
    streams = query.offset(skip).limit(limit).all()
    return [StreamResponse.model_validate(stream) for stream in streams]


@router.get("/{stream_id}", response_model=StreamResponse, tags=["streams"])
async def get_stream(
    stream_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """获取视频流详情"""
    stream = db.query(Stream).filter(Stream.id == stream_id).first()
    
    if not stream:
        raise HTTPException(status_code=404, detail="Stream not found")
    
    # 权限检查
    if not current_user.is_superuser and stream.creator_id != current_user.id:
        raise HTTPException(status_code=403, detail="Access denied")
    
    # 更新流状态
    is_online = stream_service.is_stream_online(stream_id)
    if stream.status == StreamStatus.ONLINE and not is_online:
        stream.status = StreamStatus.OFFLINE
        db.commit()
        db.refresh(stream)
    elif stream.status == StreamStatus.OFFLINE and is_online:
        stream.status = StreamStatus.ONLINE
        db.commit()
        db.refresh(stream)
    
    return StreamResponse.model_validate(stream)


@router.put("/{stream_id}", response_model=StreamResponse, tags=["streams"])
async def update_stream(
    stream_id: int,
    stream_data: StreamUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """更新视频流信息"""
    stream = db.query(Stream).filter(Stream.id == stream_id).first()
    
    if not stream:
        raise HTTPException(status_code=404, detail="Stream not found")
    
    # 权限检查
    if not current_user.is_superuser and stream.creator_id != current_user.id:
        raise HTTPException(status_code=403, detail="Access denied")
    
    # 更新字段
    update_data = stream_data.model_dump(exclude_unset=True)
    
    # 处理特殊字段
    if "status" in update_data:
        new_status = update_data.pop("status")
        if new_status == StreamStatus.ONLINE:
            # 启动流
            success = await stream_service.start_stream(stream_id)
            if success:
                stream.status = StreamStatus.ONLINE
        elif new_status == StreamStatus.OFFLINE:
            # 停止流
            success = await stream_service.stop_stream(stream_id)
            if success:
                stream.status = StreamStatus.OFFLINE
    
    # 更新录制状态
    if "is_recording" in update_data:
        stream.is_recording = update_data.pop("is_recording")
        if stream.is_recording:
            await stream_service.start_recording(stream_id)
        else:
            await stream_service.stop_recording(stream_id)
    
    # 更新其他字段
    for field, value in update_data.items():
        setattr(stream, field, value)
    
    db.commit()
    db.refresh(stream)
    return StreamResponse.model_validate(stream)


@router.delete("/{stream_id}", status_code=204, tags=["streams"])
async def delete_stream(
    stream_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """删除视频流"""
    stream = db.query(Stream).filter(Stream.id == stream_id).first()
    
    if not stream:
        raise HTTPException(status_code=404, detail="Stream not found")
    
    # 权限检查
    if not current_user.is_superuser and stream.creator_id != current_user.id:
        raise HTTPException(status_code=403, detail="Access denied")
    
    # 停止流和录制
    await stream_service.stop_stream(stream_id)
    await stream_service.stop_recording(stream_id)
    
    # 删除数据库记录
    db.delete(stream)
    db.commit()
    
    return None


@router.post("/{stream_id}/start", response_model=dict, tags=["streams"])
async def start_stream(
    stream_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """启动视频流"""
    stream = db.query(Stream).filter(Stream.id == stream_id).first()
    
    if not stream:
        raise HTTPException(status_code=404, detail="Stream not found")
    
    # 权限检查
    if not current_user.is_superuser and stream.creator_id != current_user.id:
        raise HTTPException(status_code=403, detail="Access denied")
    
    success = await stream_service.start_stream(stream_id)
    
    if success:
        stream.status = StreamStatus.ONLINE
        db.commit()
        return {"message": "Stream started successfully"}
    else:
        raise HTTPException(status_code=500, detail="Failed to start stream")


@router.post("/{stream_id}/stop", response_model=dict, tags=["streams"])
async def stop_stream(
    stream_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """停止视频流"""
    stream = db.query(Stream).filter(Stream.id == stream_id).first()
    
    if not stream:
        raise HTTPException(status_code=404, detail="Stream not found")
    
    # 权限检查
    if not current_user.is_superuser and stream.creator_id != current_user.id:
        raise HTTPException(status_code=403, detail="Access denied")
    
    success = await stream_service.stop_stream(stream_id)
    
    if success:
        stream.status = StreamStatus.OFFLINE
        db.commit()
        return {"message": "Stream stopped successfully"}
    else:
        raise HTTPException(status_code=500, detail="Failed to stop stream")


@router.post("/{stream_id}/record/start", response_model=dict, tags=["streams"])
async def start_recording(
    stream_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """开始录制视频流"""
    stream = db.query(Stream).filter(Stream.id == stream_id).first()
    
    if not stream:
        raise HTTPException(status_code=404, detail="Stream not found")
    
    # 权限检查
    if not current_user.is_superuser and stream.creator_id != current_user.id:
        raise HTTPException(status_code=403, detail="Access denied")
    
    if stream.status != StreamStatus.ONLINE:
        raise HTTPException(status_code=400, detail="Stream must be online to start recording")
    
    success = await stream_service.start_recording(stream_id)
    
    if success:
        stream.is_recording = True
        db.commit()
        return {"message": "Recording started successfully"}
    else:
        raise HTTPException(status_code=500, detail="Failed to start recording")


@router.post("/{stream_id}/record/stop", response_model=dict, tags=["streams"])
async def stop_recording(
    stream_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """停止录制视频流"""
    stream = db.query(Stream).filter(Stream.id == stream_id).first()
    
    if not stream:
        raise HTTPException(status_code=404, detail="Stream not found")
    
    # 权限检查
    if not current_user.is_superuser and stream.creator_id != current_user.id:
        raise HTTPException(status_code=403, detail="Access denied")
    
    success = await stream_service.stop_recording(stream_id)
    
    if success:
        stream.is_recording = False
        db.commit()
        return {"message": "Recording stopped successfully"}
    else:
        raise HTTPException(status_code=500, detail="Failed to stop recording")


@router.get("/{stream_id}/health", response_model=dict, tags=["streams"])
async def check_stream_health(
    stream_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """检查视频流健康状态"""
    stream = db.query(Stream).filter(Stream.id == stream_id).first()
    
    if not stream:
        raise HTTPException(status_code=404, detail="Stream not found")
    
    # 权限检查
    if not current_user.is_superuser and stream.creator_id != current_user.id:
        raise HTTPException(status_code=403, detail="Access denied")
    
    health_status = await stream_service.get_stream_health(stream_id)
    return health_status