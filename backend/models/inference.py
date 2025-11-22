from sqlalchemy import Column, String, Text, Enum, Integer, ForeignKey, Boolean, Float, JSON, DateTime, UniqueConstraint
from sqlalchemy.orm import relationship
from datetime import datetime
import enum
from .base import BaseModel


class TaskStatus(str, enum.Enum):
    """任务状态枚举"""
    PENDING = "pending"
    RUNNING = "running"
    PAUSED = "paused"
    COMPLETED = "completed"
    FAILED = "failed"


class TaskPriority(str, enum.Enum):
    """任务优先级枚举"""
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class TaskType(str, enum.Enum):
    """任务类型枚举"""
    SINGLE_STREAM_SINGLE_MODEL = "single_stream_single_model"
    SINGLE_STREAM_MULTI_MODEL = "single_stream_multi_model"
    MULTI_STREAM_SINGLE_MODEL = "multi_stream_single_model"


class InferenceTask(BaseModel):
    """推理任务表"""
    __tablename__ = "inference_tasks"
    
    name = Column(String(255), nullable=False, index=True)
    description = Column(Text)
    type = Column(Enum(TaskType), nullable=False)
    status = Column(Enum(TaskStatus), default=TaskStatus.PENDING)
    priority = Column(Enum(TaskPriority), default=TaskPriority.MEDIUM)
    
    # 关联的流和模型
    stream_id = Column(Integer, ForeignKey("streams.id"), nullable=False)
    model_id = Column(Integer, ForeignKey("models.id"), nullable=False)
    
    # 推理配置
    batch_size = Column(Integer, default=1)
    inference_interval = Column(Integer, default=1)  # 每N帧推理一次
    max_gpu_memory_mb = Column(Integer, default=4096)  # 最大GPU内存限制
    max_cpu_percent = Column(Float, default=50.0)  # 最大CPU使用率限制
    
    # 输出配置
    save_results = Column(Boolean, default=True)
    save_frames = Column(Boolean, default=False)
    push_results = Column(Boolean, default=False)
    push_url = Column(String(500))  # 推送结果的URL
    
    # 性能指标
    current_fps = Column(Float)  # 当前FPS
    avg_inference_time_ms = Column(Float)  # 平均推理时间
    total_processed_frames = Column(Integer, default=0)
    gpu_memory_usage_mb = Column(Integer)
    cpu_usage_percent = Column(Float)
    
    # 关联关系
    stream = relationship("Stream", back_populates="inference_tasks")
    model = relationship("Model", back_populates="inference_tasks")
    alert_rules = relationship("AlertRule", back_populates="task", cascade="all, delete-orphan")
    inference_results = relationship("InferenceResult", back_populates="task", cascade="all, delete-orphan")


class InferenceResult(BaseModel):
    """推理结果表"""
    __tablename__ = "inference_results"
    
    task_id = Column(Integer, ForeignKey("inference_tasks.id"), nullable=False)
    frame_id = Column(Integer, nullable=False)
    timestamp = Column(Float, nullable=False)  # 视频帧时间戳
    result_data = Column(JSON, nullable=False)  # JSON格式存储推理结果
    processed_frame_path = Column(String(500))  # 处理后的帧保存路径
    inference_time_ms = Column(Float, nullable=False)  # 推理耗时
    object_count = Column(Integer, default=0)  # 检测到的对象数量
    confidence_score = Column(Float)  # 平均置信度分数
    
    # 关联关系
    task = relationship("InferenceTask", back_populates="inference_results")
    visualizations = relationship("InferenceVisualization", back_populates="inference_result", cascade="all, delete-orphan")
    
    __table_args__ = (
        UniqueConstraint('task_id', 'frame_id', name='_task_frame_uc'),
    )


class InferenceVisualization(BaseModel):
    """推理结果可视化表"""
    __tablename__ = "inference_visualizations"
    
    inference_result_id = Column(Integer, ForeignKey("inference_results.id"), nullable=False)
    visualization_type = Column(String(50), nullable=False)  # 可视化类型：bounding_box, heatmap, trajectory等
    data = Column(JSON, nullable=False)  # 可视化数据
    thumbnail_path = Column(String(500))  # 缩略图路径
    full_image_path = Column(String(500))  # 完整可视化图像路径
    
    # 关联关系
    inference_result = relationship("InferenceResult", back_populates="visualizations")


class ResultAggregation(BaseModel):
    """推理结果聚合统计表"""
    __tablename__ = "result_aggregations"
    
    task_id = Column(Integer, ForeignKey("inference_tasks.id"), nullable=False)
    timestamp = Column(DateTime, nullable=False, default=datetime.utcnow)
    time_window_seconds = Column(Integer, nullable=False)  # 时间窗口大小
    total_objects = Column(Integer, default=0)  # 总对象数
    object_type_counts = Column(JSON, default=dict)  # 各类别对象数量
    avg_confidence = Column(Float, default=0.0)  # 平均置信度
    inference_count = Column(Integer, default=0)  # 推理次数
    avg_inference_time_ms = Column(Float, default=0.0)  # 平均推理时间
    
    # 关联关系
    task = relationship("InferenceTask")