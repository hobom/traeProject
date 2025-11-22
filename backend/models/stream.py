from sqlalchemy import Column, String, Text, Enum, Integer, ForeignKey, Boolean, Float
from sqlalchemy.orm import relationship
import enum
from .base import BaseModel


class StreamStatus(str, enum.Enum):
    """视频流状态枚举"""
    ONLINE = "online"
    OFFLINE = "offline"
    CONNECTING = "connecting"
    ERROR = "error"


class StreamType(str, enum.Enum):
    """视频流类型枚举"""
    RTSP = "rtsp"
    RTMP = "rtmp"
    HTTP_FLV = "http_flv"
    HLS = "hls"
    WEBRTC = "webrtc"
    MP4 = "mp4"
    AVI = "avi"
    MKV = "mkv"
    USB_CAMERA = "usb_camera"
    DESKTOP = "desktop"
    API_PUSH = "api_push"


class Stream(BaseModel):
    """视频流表"""
    __tablename__ = "streams"
    
    name = Column(String(255), nullable=False, index=True)
    description = Column(Text)
    type = Column(Enum(StreamType), nullable=False)
    url = Column(String(500), nullable=False)
    status = Column(Enum(StreamStatus), default=StreamStatus.OFFLINE)
    username = Column(String(100))
    password = Column(String(100))
    
    # 高级配置
    framerate = Column(Float, default=25.0)  # 帧率限制
    width = Column(Integer, default=1280)  # 宽度
    height = Column(Integer, default=720)  # 高度
    buffer_size = Column(Integer, default=10)  # 缓存大小
    reconnect_interval = Column(Integer, default=5)  # 重连间隔（秒）
    max_reconnect_attempts = Column(Integer, default=3)  # 最大重连次数
    
    # 性能指标
    latency_ms = Column(Float)  # 延迟（毫秒）
    packet_loss_rate = Column(Float)  # 丢包率
    bitrate_kbps = Column(Integer)  # 比特率（Kbps）
    
    # 录制配置
    enable_recording = Column(Boolean, default=False)
    recording_path = Column(String(500))
    recording_duration = Column(Integer)  # 每个文件录制时长（分钟）
    
    # 关联关系
    inference_tasks = relationship("InferenceTask", back_populates="stream")
    stream_metrics = relationship("StreamMetrics", back_populates="stream", cascade="all, delete-orphan")