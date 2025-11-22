from pydantic import BaseModel, Optional
from datetime import datetime
from typing import List
from models.model import ModelStatus, ModelFormat, DataType, TaskType


class ModelCreate(BaseModel):
    """模型创建模型"""
    name: str
    description: Optional[str] = None
    task_type: TaskType


class ModelUpdate(BaseModel):
    """模型更新模型"""
    name: Optional[str] = None
    description: Optional[str] = None
    status: Optional[ModelStatus] = None
    task_type: Optional[TaskType] = None
    is_default: Optional[bool] = None


class ModelResponse(BaseModel):
    """模型响应模型"""
    id: int
    name: str
    description: Optional[str]
    format: str
    status: str
    data_type: str
    task_type: str
    input_shape: Optional[str]
    output_shape: Optional[str]
    version: int
    is_default: bool
    creator_id: int
    created_at: datetime
    
    class Config:
        from_attributes = True


class ModelUploadResponse(BaseModel):
    """模型上传响应模型"""
    id: int
    name: str
    format: str
    status: str
    created_at: datetime


class ModelVersionResponse(BaseModel):
    """模型版本响应模型"""
    id: int
    model_id: int
    version: int
    format: str
    data_type: str
    created_at: datetime
    
    class Config:
        from_attributes = True


class ModelTestRequest(BaseModel):
    """模型测试请求模型"""
    image_paths: List[str]
    test_type: str = "accuracy"  # accuracy, performance


class ModelTestResponse(BaseModel):
    """模型测试响应模型"""
    model_id: int
    test_type: str
    results: List[dict]
    average_inference_time_ms: float
    accuracy: Optional[float] = None