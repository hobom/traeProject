from sqlalchemy import Column, String, Text, Enum, Integer, ForeignKey, Float, Boolean
from sqlalchemy.orm import relationship
import enum
from .base import BaseModel


class ModelStatus(str, enum.Enum):
    """模型状态枚举"""
    DRAFT = "draft"
    TESTING = "testing"
    ONLINE = "online"
    OFFLINE = "offline"


class ModelFormat(str, enum.Enum):
    """模型格式枚举"""
    PYTORCH = "pytorch"
    ONNX = "onnx"
    TENSORRT = "tensorrt"


class DataType(str, enum.Enum):
    """数据类型枚举"""
    FP32 = "fp32"
    FP16 = "fp16"
    INT8 = "int8"


class TaskType(str, enum.Enum):
    """任务类型枚举"""
    OBJECT_DETECTION = "object_detection"
    SEMANTIC_SEGMENTATION = "semantic_segmentation"
    INSTANCE_SEGMENTATION = "instance_segmentation"
    CLASSIFICATION = "classification"
    ACTION_RECOGNITION = "action_recognition"
    OCR = "ocr"
    OTHER = "other"


class Model(BaseModel):
    """模型表"""
    __tablename__ = "models"
    
    name = Column(String(255), nullable=False, index=True)
    description = Column(Text)
    format = Column(Enum(ModelFormat), nullable=False)
    status = Column(Enum(ModelStatus), default=ModelStatus.DRAFT)
    file_path = Column(String(500), nullable=False)
    original_file_path = Column(String(500))  # 原始模型文件路径
    data_type = Column(Enum(DataType), default=DataType.FP32)
    task_type = Column(Enum(TaskType), default=TaskType.OTHER)
    input_shape = Column(String(255))  # JSON格式存储输入形状
    output_shape = Column(String(255))  # JSON格式存储输出形状
    version = Column(Integer, default=1)
    is_default = Column(Boolean, default=False)
    creator_id = Column(Integer, nullable=False)
    
    # 性能指标
    inference_time_ms = Column(Float)  # 平均推理时间（毫秒）
    gpu_memory_mb = Column(Integer)  # GPU内存占用
    cpu_usage_percent = Column(Float)  # CPU使用率
    
    # 关联关系
    versions = relationship("ModelVersion", back_populates="model", cascade="all, delete-orphan")
    inference_tasks = relationship("InferenceTask", back_populates="model")


class ModelVersion(BaseModel):
    """模型版本表"""
    __tablename__ = "model_versions"
    
    model_id = Column(Integer, ForeignKey("models.id"), nullable=False)
    version = Column(Integer, nullable=False)
    file_path = Column(String(500), nullable=False)
    format = Column(Enum(ModelFormat), nullable=False)
    data_type = Column(Enum(DataType), default=DataType.FP32)
    
    # 关联关系
    model = relationship("Model", back_populates="versions")