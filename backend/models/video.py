from sqlalchemy import Column, Integer, String, Boolean, DateTime, ForeignKey, Text, Enum, Float
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
import enum

from core.database import Base


class StreamStatus(enum.Enum):
    """视频流状态枚举"""
    INACTIVE = "inactive"  # 未激活
    ACTIVE = "active"      # 活跃中
    PAUSED = "paused"      # 已暂停
    ERROR = "error"        # 错误
    STOPPED = "stopped"    # 已停止


class StreamType(enum.Enum):
    """视频流类型枚举"""
    RTSP = "rtsp"          # RTSP流
    RTMP = "rtmp"          # RTMP流
    HLS = "hls"            # HLS流
    HTTP = "http"          # HTTP流
    WEBCAM = "webcam"      # 本地摄像头
    FILE = "file"          # 视频文件


class DecodingStatus(enum.Enum):
    """解码状态枚举"""
    IDLE = "idle"          # 空闲
    DECODING = "decoding"  # 解码中
    ERROR = "error"        # 错误


class VideoSource(Base):
    """视频源模型"""
    __tablename__ = "video_sources"
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), nullable=False, comment="视频源名称")
    description = Column(Text, nullable=True, comment="视频源描述")
    stream_url = Column(String(512), nullable=False, comment="视频流URL")
    stream_type = Column(Enum(StreamType), nullable=False, default=StreamType.RTSP, comment="视频流类型")
    status = Column(Enum(StreamStatus), nullable=False, default=StreamStatus.INACTIVE, comment="当前状态")
    
    # 连接配置
    username = Column(String(100), nullable=True, comment="连接用户名")
    password = Column(String(100), nullable=True, comment="连接密码")
    reconnect_attempts = Column(Integer, default=3, comment="重连尝试次数")
    reconnect_interval = Column(Integer, default=5, comment="重连间隔(秒)")
    
    # 视频参数
    fps = Column(Float, nullable=True, comment="帧率")
    width = Column(Integer, nullable=True, comment="宽度")
    height = Column(Integer, nullable=True, comment="高度")
    resolution = Column(String(20), nullable=True, comment="分辨率描述")
    
    # 处理配置
    enable_preprocessing = Column(Boolean, default=True, comment="是否启用预处理")
    preprocessing_config = Column(Text, nullable=True, comment="预处理配置JSON")
    frame_interval = Column(Integer, default=1, comment="帧采样间隔")
    
    # 推理配置
    enable_inference = Column(Boolean, default=True, comment="是否启用推理")
    model_id = Column(Integer, ForeignKey("models.id"), nullable=True, comment="关联的模型ID")
    inference_config = Column(Text, nullable=True, comment="推理配置JSON")
    
    # 系统字段
    created_by = Column(Integer, ForeignKey("users.id"), nullable=True, comment="创建用户ID")
    created_at = Column(DateTime(timezone=True), server_default=func.now(), comment="创建时间")
    updated_at = Column(DateTime(timezone=True), onupdate=func.now(), comment="更新时间")
    is_deleted = Column(Boolean, default=False, comment="是否删除")
    
    # 关系
    model = relationship("Model", backref="video_sources")
    creator = relationship("User", backref="video_sources")
    streams = relationship("StreamInstance", back_populates="video_source")
    decoding_stats = relationship("DecodingStats", back_populates="video_source", cascade="all, delete-orphan")


class StreamInstance(Base):
    """视频流实例模型"""
    __tablename__ = "stream_instances"
    
    id = Column(Integer, primary_key=True, index=True)
    video_source_id = Column(Integer, ForeignKey("video_sources.id"), nullable=False, comment="视频源ID")
    instance_name = Column(String(255), nullable=False, comment="实例名称")
    status = Column(Enum(StreamStatus), nullable=False, default=StreamStatus.INACTIVE, comment="实例状态")
    
    # 技术信息
    ffmpeg_process_id = Column(Integer, nullable=True, comment="FFmpeg进程ID")
    internal_url = Column(String(512), nullable=True, comment="内部访问URL")
    rtsp_server_port = Column(Integer, nullable=True, comment="RTSP服务器端口")
    websocket_port = Column(Integer, nullable=True, comment="WebSocket端口")
    
    # 资源使用
    cpu_usage = Column(Float, default=0.0, comment="CPU使用率(%)")
    memory_usage = Column(Float, default=0.0, comment="内存使用量(MB)")
    
    # 错误信息
    last_error = Column(Text, nullable=True, comment="最后错误信息")
    error_count = Column(Integer, default=0, comment="错误计数")
    
    # 时间信息
    started_at = Column(DateTime(timezone=True), nullable=True, comment="启动时间")
    stopped_at = Column(DateTime(timezone=True), nullable=True, comment="停止时间")
    last_heartbeat = Column(DateTime(timezone=True), nullable=True, comment="最后心跳时间")
    created_at = Column(DateTime(timezone=True), server_default=func.now(), comment="创建时间")
    updated_at = Column(DateTime(timezone=True), onupdate=func.now(), comment="更新时间")
    
    # 关系
    video_source = relationship("VideoSource", back_populates="streams")
    snapshots = relationship("StreamSnapshot", back_populates="stream_instance", cascade="all, delete-orphan")
    hls_playlists = relationship("HLSPPlaylist", back_populates="stream_instance", cascade="all, delete-orphan")


class DecodingStats(Base):
    """解码统计信息模型"""
    __tablename__ = "decoding_stats"
    
    id = Column(Integer, primary_key=True, index=True)
    video_source_id = Column(Integer, ForeignKey("video_sources.id"), nullable=False, comment="视频源ID")
    decoding_status = Column(Enum(DecodingStatus), nullable=False, default=DecodingStatus.IDLE, comment="解码状态")
    
    # 性能指标
    fps_actual = Column(Float, default=0.0, comment="实际帧率")
    fps_target = Column(Float, default=25.0, comment="目标帧率")
    frame_drop_count = Column(Integer, default=0, comment="丢帧计数")
    total_frames_processed = Column(Integer, default=0, comment="已处理总帧数")
    processing_time_ms = Column(Float, default=0.0, comment="平均处理时间(毫秒)")
    
    # 时间信息
    recorded_at = Column(DateTime(timezone=True), server_default=func.now(), comment="记录时间")
    
    # 关系
    video_source = relationship("VideoSource", back_populates="decoding_stats")


class StreamSnapshot(Base):
    """视频流快照模型"""
    __tablename__ = "stream_snapshots"
    
    id = Column(Integer, primary_key=True, index=True)
    stream_instance_id = Column(Integer, ForeignKey("stream_instances.id"), nullable=False, comment="流实例ID")
    snapshot_path = Column(String(512), nullable=False, comment="快照文件路径")
    thumbnail_path = Column(String(512), nullable=True, comment="缩略图路径")
    width = Column(Integer, nullable=True, comment="快照宽度")
    height = Column(Integer, nullable=True, comment="快照高度")
    file_size = Column(Integer, nullable=True, comment="文件大小(字节)")
    created_at = Column(DateTime(timezone=True), server_default=func.now(), comment="创建时间")
    
    # 关系
    stream_instance = relationship("StreamInstance", back_populates="snapshots")


class HLSPPlaylist(Base):
    """HLS播放列表模型"""
    __tablename__ = "hls_playlists"
    
    id = Column(Integer, primary_key=True, index=True)
    stream_instance_id = Column(Integer, ForeignKey("stream_instances.id"), nullable=False, comment="流实例ID")
    playlist_path = Column(String(512), nullable=False, comment="播放列表路径")
    stream_url = Column(String(512), nullable=False, comment="HLS流访问URL")
    segment_duration = Column(Float, default=2.0, comment="分段时长(秒)")
    segments_count = Column(Integer, default=5, comment="保留的分段数量")
    is_active = Column(Boolean, default=True, comment="是否激活")
    created_at = Column(DateTime(timezone=True), server_default=func.now(), comment="创建时间")
    updated_at = Column(DateTime(timezone=True), onupdate=func.now(), comment="更新时间")
    
    # 关系
    stream_instance = relationship("StreamInstance", back_populates="hls_playlists")