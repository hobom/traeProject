from pydantic import BaseModel, Optional, Field
from datetime import datetime
from typing import List, Dict, Any
from models.stream import StreamStatus, StreamType


class StreamCreate(BaseModel):
    """视频流创建模型"""
    name: str
    description: Optional[str] = None
    stream_type: StreamType
    url: str
    username: Optional[str] = None
    password: Optional[str] = None
    frame_rate: Optional[int] = Field(default=30, ge=1, le=120)
    resolution_width: Optional[int] = Field(default=1280, ge=1)
    resolution_height: Optional[int] = Field(default=720, ge=1)
    buffer_size: Optional[int] = Field(default=10, ge=1, le=100)
    is_recording: Optional[bool] = False
    recording_duration: Optional[int] = Field(default=3600, ge=60)
    auto_start: Optional[bool] = False


class StreamUpdate(BaseModel):
    """视频流更新模型"""
    name: Optional[str] = None
    description: Optional[str] = None
    url: Optional[str] = None
    username: Optional[str] = None
    password: Optional[str] = None
    frame_rate: Optional[int] = Field(None, ge=1, le=120)
    resolution_width: Optional[int] = Field(None, ge=1)
    resolution_height: Optional[int] = Field(None, ge=1)
    buffer_size: Optional[int] = Field(None, ge=1, le=100)
    is_recording: Optional[bool] = None
    recording_duration: Optional[int] = Field(None, ge=60)
    status: Optional[StreamStatus] = None


class StreamResponse(BaseModel):
    """视频流响应模型"""
    id: int
    name: str
    description: Optional[str]
    stream_type: str
    url: str
    status: str
    frame_rate: int
    resolution_width: int
    resolution_height: int
    buffer_size: int
    is_recording: bool
    recording_duration: int
    last_accessed: Optional[datetime]
    created_at: datetime
    updated_at: datetime
    creator_id: int
    
    class Config:
        from_attributes = True


class StreamHealthResponse(BaseModel):
    """视频流健康状态响应模型"""
    stream_id: int
    is_healthy: bool
    status: str
    frame_rate: Optional[float]
    latency_ms: Optional[float]
    packet_loss_rate: Optional[float]
    last_check_time: datetime


class StreamRecordingInfo(BaseModel):
    """视频流录制信息模型"""
    is_recording: bool
    recording_file_path: Optional[str]
    recording_start_time: Optional[datetime]
    recording_duration: Optional[float]
    file_size_mb: Optional[float]


class StreamListQuery(BaseModel):
    """视频流列表查询参数模型"""
    skip: int = Field(0, ge=0)
    limit: int = Field(100, ge=1, le=100)
    status: Optional[str] = None
    stream_type: Optional[str] = None
    search: Optional[str] = None