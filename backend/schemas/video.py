from pydantic import BaseModel, Field, validator, HttpUrl
from typing import Optional, List, Dict, Any, Union
from datetime import datetime
from enum import Enum
import json


class StreamStatusEnum(str, Enum):
    """视频流状态枚举"""
    INACTIVE = "inactive"
    ACTIVE = "active"
    PAUSED = "paused"
    ERROR = "error"
    STOPPED = "stopped"


class StreamTypeEnum(str, Enum):
    """视频流类型枚举"""
    RTSP = "rtsp"
    RTMP = "rtmp"
    HLS = "hls"
    HTTP = "http"
    WEBCAM = "webcam"
    FILE = "file"


class DecodingStatusEnum(str, Enum):
    """解码状态枚举"""
    IDLE = "idle"
    DECODING = "decoding"
    ERROR = "error"


class VideoSourceBase(BaseModel):
    """视频源基础模型"""
    name: str = Field(..., min_length=1, max_length=255, description="视频源名称")
    description: Optional[str] = Field(None, description="视频源描述")
    stream_url: str = Field(..., description="视频流URL")
    stream_type: StreamTypeEnum = Field(..., description="视频流类型")
    username: Optional[str] = Field(None, max_length=100, description="连接用户名")
    password: Optional[str] = Field(None, max_length=100, description="连接密码")
    reconnect_attempts: int = Field(3, ge=0, le=10, description="重连尝试次数")
    reconnect_interval: int = Field(5, ge=1, le=60, description="重连间隔(秒)")
    enable_preprocessing: bool = Field(True, description="是否启用预处理")
    preprocessing_config: Optional[Dict[str, Any]] = Field(None, description="预处理配置")
    frame_interval: int = Field(1, ge=1, description="帧采样间隔")
    enable_inference: bool = Field(True, description="是否启用推理")
    model_id: Optional[int] = Field(None, description="关联的模型ID")
    inference_config: Optional[Dict[str, Any]] = Field(None, description="推理配置")
    
    @validator('preprocessing_config', 'inference_config', pre=True)
    def validate_json_config(cls, v):
        if isinstance(v, str):
            try:
                return json.loads(v)
            except json.JSONDecodeError:
                raise ValueError("配置必须是有效的JSON字符串")
        return v


class VideoSourceCreate(VideoSourceBase):
    """创建视频源请求模型"""
    pass


class VideoSourceUpdate(BaseModel):
    """更新视频源请求模型"""
    name: Optional[str] = Field(None, min_length=1, max_length=255, description="视频源名称")
    description: Optional[str] = Field(None, description="视频源描述")
    stream_url: Optional[str] = Field(None, description="视频流URL")
    stream_type: Optional[StreamTypeEnum] = Field(None, description="视频流类型")
    username: Optional[str] = Field(None, max_length=100, description="连接用户名")
    password: Optional[str] = Field(None, max_length=100, description="连接密码")
    reconnect_attempts: Optional[int] = Field(None, ge=0, le=10, description="重连尝试次数")
    reconnect_interval: Optional[int] = Field(None, ge=1, le=60, description="重连间隔(秒)")
    enable_preprocessing: Optional[bool] = Field(None, description="是否启用预处理")
    preprocessing_config: Optional[Dict[str, Any]] = Field(None, description="预处理配置")
    frame_interval: Optional[int] = Field(None, ge=1, description="帧采样间隔")
    enable_inference: Optional[bool] = Field(None, description="是否启用推理")
    model_id: Optional[int] = Field(None, description="关联的模型ID")
    inference_config: Optional[Dict[str, Any]] = Field(None, description="推理配置")
    
    @validator('preprocessing_config', 'inference_config', pre=True)
    def validate_json_config(cls, v):
        if isinstance(v, str):
            try:
                return json.loads(v)
            except json.JSONDecodeError:
                raise ValueError("配置必须是有效的JSON字符串")
        return v


class VideoSourceResponse(VideoSourceBase):
    """视频源响应模型"""
    id: int
    status: StreamStatusEnum
    fps: Optional[float]
    width: Optional[int]
    height: Optional[int]
    resolution: Optional[str]
    created_by: Optional[int]
    created_at: datetime
    updated_at: Optional[datetime]
    
    class Config:
        orm_mode = True


class StreamInstanceBase(BaseModel):
    """流实例基础模型"""
    instance_name: str = Field(..., min_length=1, max_length=255, description="实例名称")


class StreamInstanceCreate(StreamInstanceBase):
    """创建流实例请求模型"""
    pass


class StreamInstanceResponse(BaseModel):
    """流实例响应模型"""
    id: int
    video_source_id: int
    instance_name: str
    status: StreamStatusEnum
    internal_url: Optional[str]
    rtsp_server_port: Optional[int]
    websocket_port: Optional[int]
    cpu_usage: float
    memory_usage: float
    last_error: Optional[str]
    error_count: int
    started_at: Optional[datetime]
    stopped_at: Optional[datetime]
    last_heartbeat: Optional[datetime]
    created_at: datetime
    updated_at: Optional[datetime]
    
    class Config:
        orm_mode = True


class DecodingStatsResponse(BaseModel):
    """解码统计信息响应模型"""
    id: int
    video_source_id: int
    decoding_status: DecodingStatusEnum
    fps_actual: float
    fps_target: float
    frame_drop_count: int
    total_frames_processed: int
    processing_time_ms: float
    recorded_at: datetime
    
    class Config:
        orm_mode = True


class StreamSnapshotResponse(BaseModel):
    """流快照响应模型"""
    id: int
    stream_instance_id: int
    snapshot_path: str
    thumbnail_path: Optional[str]
    width: Optional[int]
    height: Optional[int]
    file_size: Optional[int]
    created_at: datetime
    
    class Config:
        orm_mode = True


class HLSPPlaylistResponse(BaseModel):
    """HLS播放列表响应模型"""
    id: int
    stream_instance_id: int
    playlist_path: str
    stream_url: str
    segment_duration: float
    segments_count: int
    is_active: bool
    created_at: datetime
    updated_at: Optional[datetime]
    
    class Config:
        orm_mode = True


class StartStreamRequest(BaseModel):
    """启动流请求模型"""
    enable_preprocessing: Optional[bool] = Field(True, description="是否启用预处理")
    enable_inference: Optional[bool] = Field(True, description="是否启用推理")
    enable_hls: Optional[bool] = Field(False, description="是否启用HLS流")
    enable_websocket: Optional[bool] = Field(True, description="是否启用WebSocket流")
    frame_interval: Optional[int] = Field(1, ge=1, le=30, description="帧采样间隔")


class StopStreamRequest(BaseModel):
    """停止流请求模型"""
    save_snapshot: bool = Field(False, description="是否保存最后一帧快照")


class PauseStreamRequest(BaseModel):
    """暂停流请求模型"""
    save_snapshot: bool = Field(False, description="是否保存最后一帧快照")


class VideoSourceStats(BaseModel):
    """视频源统计信息"""
    source_id: int
    source_name: str
    current_status: StreamStatusEnum
    active_instances: int
    average_fps: float
    total_frames_processed: int
    error_rate: float
    uptime_seconds: int
    
    class Config:
        orm_mode = True


class StreamConfig(BaseModel):
    """流配置模型"""
    buffer_size: int = Field(10, ge=1, le=100, description="缓冲区大小(帧)")
    max_connections: int = Field(5, ge=1, le=100, description="最大连接数")
    enable_stream_copy: bool = Field(False, description="是否启用流复制")
    additional_ffmpeg_params: Optional[str] = Field(None, description="额外的FFmpeg参数")