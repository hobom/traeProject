import os
import logging
from typing import List, Optional, Dict, Any
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query, WebSocket, WebSocketDisconnect
from sqlalchemy.orm import Session
from sqlalchemy import desc, asc
from pydantic import ValidationError

from models.video import VideoSource, StreamInstance, StreamStatus, StreamType
from models.user import User, Role
from schemas.video import (
    VideoSourceBase, VideoSourceCreate, VideoSourceUpdate, VideoSourceResponse,
    StreamInstanceCreate, StreamInstanceResponse, StreamInstanceUpdate,
    StartStreamRequest, StopStreamRequest, PauseStreamRequest,
    ResumeStreamRequest, VideoSourceStats
)
from services.video.video_stream_service import VideoStreamService
from utils.ffmpeg_utils import FFmpegUtils
from utils.file_utils import ensure_directory_exists
from core.database import get_db
from core.security import get_current_user
from core.config import settings

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/video", tags=["video"])

# 初始化服务
video_stream_service = VideoStreamService(settings.video_config)
ffmpeg_utils = FFmpegUtils(settings.ffmpeg_path, settings.ffprobe_path)


@router.post("/sources", response_model=VideoSourceResponse)
def create_video_source(
    source_data: VideoSourceCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """创建视频源"""
    try:
        # 检查权限
        if current_user.role not in [Role.ADMIN, Role.OPERATOR]:
            raise HTTPException(status_code=403, detail="权限不足")
        
        # 验证流URL是否可访问
        if not _validate_stream_url(source_data.stream_url, source_data.stream_type):
            raise HTTPException(status_code=400, detail="流URL无法访问或格式无效")
        
        # 创建视频源
        source = VideoSource(**source_data.dict())
        source.created_by = current_user.id
        db.add(source)
        db.commit()
        db.refresh(source)
        
        logger.info(f"创建视频源: {source.name}, ID: {source.id}")
        return _convert_to_response(source)
        
    except HTTPException:
        raise
    except ValidationError as e:
        raise HTTPException(status_code=400, detail=f"数据验证错误: {str(e)}")
    except Exception as e:
        db.rollback()
        logger.error(f"创建视频源失败: {str(e)}")
        raise HTTPException(status_code=500, detail=f"创建视频源失败: {str(e)}")


@router.get("/sources", response_model=List[VideoSourceResponse])
def list_video_sources(
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
    status: Optional[StreamStatus] = None,
    stream_type: Optional[StreamType] = None,
    search: Optional[str] = None,
    sort_by: str = Query("created_at", regex="^(created_at|name|status)$"),
    sort_order: str = Query("desc", regex="^(asc|desc)$"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """列出视频源"""
    try:
        query = db.query(VideoSource).filter(VideoSource.is_deleted == False)
        
        # 过滤
        if status:
            query = query.filter(VideoSource.status == status)
        if stream_type:
            query = query.filter(VideoSource.stream_type == stream_type)
        if search:
            query = query.filter(VideoSource.name.ilike(f"%{search}%"))
        
        # 排序
        order_column = getattr(VideoSource, sort_by)
        if sort_order == "desc":
            query = query.order_by(desc(order_column))
        else:
            query = query.order_by(asc(order_column))
        
        # 分页
        total = query.count()
        offset = (page - 1) * page_size
        sources = query.offset(offset).limit(page_size).all()
        
        # 转换为响应格式
        response_list = [_convert_to_response(source) for source in sources]
        
        # 添加分页信息到响应头
        headers = {
            "X-Total-Count": str(total),
            "X-Page": str(page),
            "X-Page-Size": str(page_size),
            "X-Total-Pages": str((total + page_size - 1) // page_size)
        }
        
        return response_list
        
    except Exception as e:
        logger.error(f"获取视频源列表失败: {str(e)}")
        raise HTTPException(status_code=500, detail="获取视频源列表失败")


@router.get("/sources/{source_id}", response_model=VideoSourceResponse)
def get_video_source(
    source_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """获取视频源详情"""
    try:
        source = db.query(VideoSource).filter(
            VideoSource.id == source_id,
            VideoSource.is_deleted == False
        ).first()
        
        if not source:
            raise HTTPException(status_code=404, detail="视频源不存在")
        
        return _convert_to_response(source)
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"获取视频源详情失败: {str(e)}")
        raise HTTPException(status_code=500, detail="获取视频源详情失败")


@router.put("/sources/{source_id}", response_model=VideoSourceResponse)
def update_video_source(
    source_id: int,
    source_data: VideoSourceUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """更新视频源"""
    try:
        # 检查权限
        if current_user.role not in [Role.ADMIN, Role.OPERATOR]:
            raise HTTPException(status_code=403, detail="权限不足")
        
        source = db.query(VideoSource).filter(
            VideoSource.id == source_id,
            VideoSource.is_deleted == False
        ).first()
        
        if not source:
            raise HTTPException(status_code=404, detail="视频源不存在")
        
        # 如果更新了流URL，验证是否可访问
        update_data = source_data.dict(exclude_unset=True)
        if "stream_url" in update_data or "stream_type" in update_data:
            stream_url = update_data.get("stream_url", source.stream_url)
            stream_type = update_data.get("stream_type", source.stream_type)
            if not _validate_stream_url(stream_url, stream_type):
                raise HTTPException(status_code=400, detail="流URL无法访问或格式无效")
        
        # 更新字段
        for key, value in update_data.items():
            setattr(source, key, value)
        
        source.updated_at = datetime.utcnow()
        source.updated_by = current_user.id
        
        db.commit()
        db.refresh(source)
        
        logger.info(f"更新视频源: {source.name}, ID: {source.id}")
        return _convert_to_response(source)
        
    except HTTPException:
        raise
    except ValidationError as e:
        raise HTTPException(status_code=400, detail=f"数据验证错误: {str(e)}")
    except Exception as e:
        db.rollback()
        logger.error(f"更新视频源失败: {str(e)}")
        raise HTTPException(status_code=500, detail="更新视频源失败")


@router.delete("/sources/{source_id}")
def delete_video_source(
    source_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """删除视频源"""
    try:
        # 检查权限
        if current_user.role not in [Role.ADMIN, Role.OPERATOR]:
            raise HTTPException(status_code=403, detail="权限不足")
        
        source = db.query(VideoSource).filter(
            VideoSource.id == source_id,
            VideoSource.is_deleted == False
        ).first()
        
        if not source:
            raise HTTPException(status_code=404, detail="视频源不存在")
        
        # 检查是否有活跃的流实例
        active_instances = db.query(StreamInstance).filter(
            StreamInstance.video_source_id == source_id,
            StreamInstance.status == StreamStatus.ACTIVE
        ).count()
        
        if active_instances > 0:
            raise HTTPException(
                status_code=400,
                detail="视频源有活跃的流实例，请先停止所有流实例后再删除"
            )
        
        # 软删除
        source.is_deleted = True
        source.deleted_at = datetime.utcnow()
        source.deleted_by = current_user.id
        
        db.commit()
        
        logger.info(f"删除视频源: {source.name}, ID: {source.id}")
        return {"message": "视频源删除成功"}
        
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        logger.error(f"删除视频源失败: {str(e)}")
        raise HTTPException(status_code=500, detail="删除视频源失败")


@router.post("/sources/{source_id}/streams", response_model=StreamInstanceResponse)
def start_stream(
    source_id: int,
    start_request: StartStreamRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """启动视频流"""
    try:
        # 检查权限
        if current_user.role not in [Role.ADMIN, Role.OPERATOR]:
            raise HTTPException(status_code=403, detail="权限不足")
        
        # 启动流
        instance = video_stream_service.start_stream(db, source_id, start_request)
        
        logger.info(f"启动流实例: {instance.instance_name}, ID: {instance.id}")
        return _convert_instance_to_response(instance)
        
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.error(f"启动视频流失败: {str(e)}")
        raise HTTPException(status_code=500, detail=f"启动视频流失败: {str(e)}")


@router.get("/streams", response_model=List[StreamInstanceResponse])
def list_stream_instances(
    source_id: Optional[int] = None,
    status: Optional[StreamStatus] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
    sort_by: str = Query("created_at", regex="^(created_at|instance_name|status)$"),
    sort_order: str = Query("desc", regex="^(asc|desc)$"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """列出流实例"""
    try:
        query = db.query(StreamInstance)
        
        # 过滤
        if source_id:
            query = query.filter(StreamInstance.video_source_id == source_id)
        if status:
            query = query.filter(StreamInstance.status == status)
        
        # 排序
        order_column = getattr(StreamInstance, sort_by)
        if sort_order == "desc":
            query = query.order_by(desc(order_column))
        else:
            query = query.order_by(asc(order_column))
        
        # 分页
        total = query.count()
        offset = (page - 1) * page_size
        instances = query.offset(offset).limit(page_size).all()
        
        # 转换为响应格式
        response_list = [_convert_instance_to_response(instance) for instance in instances]
        
        # 添加分页信息到响应头
        headers = {
            "X-Total-Count": str(total),
            "X-Page": str(page),
            "X-Page-Size": str(page_size),
            "X-Total-Pages": str((total + page_size - 1) // page_size)
        }
        
        return response_list
        
    except Exception as e:
        logger.error(f"获取流实例列表失败: {str(e)}")
        raise HTTPException(status_code=500, detail="获取流实例列表失败")


@router.get("/streams/{instance_id}", response_model=StreamInstanceResponse)
def get_stream_instance(
    instance_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """获取流实例详情"""
    try:
        instance = db.query(StreamInstance).filter(
            StreamInstance.id == instance_id
        ).first()
        
        if not instance:
            raise HTTPException(status_code=404, detail="流实例不存在")
        
        return _convert_instance_to_response(instance)
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"获取流实例详情失败: {str(e)}")
        raise HTTPException(status_code=500, detail="获取流实例详情失败")


@router.post("/streams/{instance_id}/stop")
def stop_stream(
    instance_id: int,
    request: StopStreamRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """停止视频流"""
    try:
        # 检查权限
        if current_user.role not in [Role.ADMIN, Role.OPERATOR]:
            raise HTTPException(status_code=403, detail="权限不足")
        
        # 停止流
        video_stream_service.stop_stream(db, instance_id, request.save_snapshot)
        
        logger.info(f"停止流实例: {instance_id}")
        return {"message": "视频流已停止"}
        
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.error(f"停止视频流失败: {str(e)}")
        raise HTTPException(status_code=500, detail=f"停止视频流失败: {str(e)}")


@router.post("/streams/{instance_id}/pause")
def pause_stream(
    instance_id: int,
    request: PauseStreamRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """暂停视频流"""
    try:
        # 检查权限
        if current_user.role not in [Role.ADMIN, Role.OPERATOR]:
            raise HTTPException(status_code=403, detail="权限不足")
        
        # 暂停流
        video_stream_service.pause_stream(db, instance_id, request.save_snapshot)
        
        logger.info(f"暂停流实例: {instance_id}")
        return {"message": "视频流已暂停"}
        
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"暂停视频流失败: {str(e)}")
        raise HTTPException(status_code=500, detail=f"暂停视频流失败: {str(e)}")


@router.post("/streams/{instance_id}/resume")
def resume_stream(
    instance_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """恢复视频流"""
    try:
        # 检查权限
        if current_user.role not in [Role.ADMIN, Role.OPERATOR]:
            raise HTTPException(status_code=403, detail="权限不足")
        
        # 恢复流
        video_stream_service.resume_stream(db, instance_id)
        
        logger.info(f"恢复流实例: {instance_id}")
        return {"message": "视频流已恢复"}
        
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"恢复视频流失败: {str(e)}")
        raise HTTPException(status_code=500, detail=f"恢复视频流失败: {str(e)}")


@router.get("/sources/{source_id}/stats", response_model=VideoSourceStats)
def get_video_source_stats(
    source_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """获取视频源统计信息"""
    try:
        stats = video_stream_service.get_stream_stats(source_id, db)
        return stats
        
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.error(f"获取视频源统计信息失败: {str(e)}")
        raise HTTPException(status_code=500, detail="获取视频源统计信息失败")


@router.post("/sources/{source_id}/test")
def test_video_source(
    source_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """测试视频源连接"""
    try:
        source = db.query(VideoSource).filter(
            VideoSource.id == source_id,
            VideoSource.is_deleted == False
        ).first()
        
        if not source:
            raise HTTPException(status_code=404, detail="视频源不存在")
        
        # 测试连接
        is_connected, bandwidth_info = _test_stream_connection(source)
        
        if is_connected:
            # 更新视频源的连接状态
            source.connection_status = True
            if bandwidth_info:
                source.bandwidth_estimate = bandwidth_info.get("estimated_bandwidth_mbps")
            db.commit()
            
            return {
                "status": "success",
                "message": "视频源连接测试成功",
                "bandwidth_info": bandwidth_info
            }
        else:
            source.connection_status = False
            db.commit()
            
            raise HTTPException(
                status_code=400,
                detail="视频源连接测试失败，请检查URL和网络连接"
            )
            
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"测试视频源连接失败: {str(e)}")
        raise HTTPException(status_code=500, detail=f"测试视频源连接失败: {str(e)}")


@router.websocket("/streams/{instance_id}/ws")
async def websocket_endpoint(
    websocket: WebSocket,
    instance_id: int,
    db: Session = Depends(get_db)
):
    """WebSocket视频流端点"""
    try:
        # 验证流实例存在
        instance = db.query(StreamInstance).filter(
            StreamInstance.id == instance_id
        ).first()
        
        if not instance:
            await websocket.close(code=4001, reason="流实例不存在")
            return
        
        if instance.status != StreamStatus.ACTIVE:
            await websocket.close(code=4002, reason="流实例未活跃")
            return
        
        # 开始WebSocket流
        async with video_stream_service.websocket_stream(instance_id, websocket):
            # 流处理在上下文管理器中进行
            pass
            
    except WebSocketDisconnect:
        logger.info(f"WebSocket连接断开: {instance_id}")
    except Exception as e:
        logger.error(f"WebSocket流错误: {str(e)}")
        try:
            await websocket.close(code=1011, reason=str(e))
        except:
            pass


# 辅助函数
def _convert_to_response(source: VideoSource) -> VideoSourceResponse:
    """将数据库模型转换为响应模型"""
    return VideoSourceResponse(
        id=source.id,
        name=source.name,
        description=source.description,
        stream_url=source.stream_url,
        stream_type=source.stream_type,
        status=source.status,
        connection_status=source.connection_status,
        username=source.username,
        reconnect_interval=source.reconnect_interval,
        fps=source.fps,
        resolution=source.resolution,
        bandwidth_estimate=source.bandwidth_estimate,
        rtsp_server_port=source.rtsp_server_port,
        created_at=source.created_at,
        updated_at=source.updated_at,
        created_by=source.created_by,
        updated_by=source.updated_by
    )


def _convert_instance_to_response(instance: StreamInstance) -> StreamInstanceResponse:
    """将流实例数据库模型转换为响应模型"""
    return StreamInstanceResponse(
        id=instance.id,
        video_source_id=instance.video_source_id,
        instance_name=instance.instance_name,
        status=instance.status,
        ffmpeg_process_id=instance.ffmpeg_process_id,
        rtsp_server_port=instance.rtsp_server_port,
        websocket_port=instance.websocket_port,
        internal_url=instance.internal_url,
        external_url=instance.external_url,
        error_count=instance.error_count,
        last_error=instance.last_error,
        started_at=instance.started_at,
        stopped_at=instance.stopped_at,
        last_heartbeat=instance.last_heartbeat,
        created_at=instance.created_at
    )


def _validate_stream_url(stream_url: str, stream_type: StreamType) -> bool:
    """验证流URL是否有效"""
    try:
        # 根据流类型进行不同的验证
        if stream_type == StreamType.RTSP:
            # 尝试连接RTSP流
            try:
                ffmpeg_utils.capture_rtsp_frame(stream_url, os.devnull, timeout=5)
                return True
            except:
                return False
        elif stream_type == StreamType.HTTP:
            # 验证HTTP URL格式
            import re
            http_pattern = r'^https?://'
            return bool(re.match(http_pattern, stream_url))
        elif stream_type == StreamType.WEBCAM:
            # 验证摄像头索引或路径
            return stream_url.isdigit() or os.path.exists(stream_url)
        else:
            return True
    except:
        return False


def _test_stream_connection(source: VideoSource) -> tuple[bool, Optional[Dict[str, Any]]]:
    """测试流连接并获取带宽信息"""
    try:
        if source.stream_type == StreamType.RTSP or source.stream_type == StreamType.HTTP:
            # 估计带宽
            bandwidth_info = ffmpeg_utils.estimate_stream_bandwidth(
                source.stream_url, sample_duration=5
            )
            return True, bandwidth_info
        elif source.stream_type == StreamType.WEBCAM:
            # 测试摄像头设备
            import cv2
            cap = cv2.VideoCapture(int(source.stream_url) if source.stream_url.isdigit() else source.stream_url)
            is_connected = cap.isOpened()
            cap.release()
            return is_connected, None
        else:
            return False, None
    except:
        return False, None