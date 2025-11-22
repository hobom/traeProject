from pydantic import BaseModel, Optional, Field
from datetime import datetime
from typing import List, Dict, Any, Union
from models.inference import TaskStatus, TaskPriority, TaskType


class InferenceTaskCreate(BaseModel):
    """推理任务创建模型"""
    name: str
    description: Optional[str] = None
    task_type: TaskType
    model_id: int
    stream_id: int
    batch_size: Optional[int] = Field(default=1, ge=1, le=32)
    inference_frequency: Optional[int] = Field(default=1, ge=1, le=30)
    priority: Optional[TaskPriority] = TaskPriority.MEDIUM
    save_results: Optional[bool] = True
    push_to_mqtt: Optional[bool] = False
    mqtt_topic: Optional[str] = None


class InferenceTaskUpdate(BaseModel):
    """推理任务更新模型"""
    name: Optional[str] = None
    description: Optional[str] = None
    status: Optional[TaskStatus] = None
    priority: Optional[TaskPriority] = None
    batch_size: Optional[int] = Field(None, ge=1, le=32)
    inference_frequency: Optional[int] = Field(None, ge=1, le=30)
    save_results: Optional[bool] = None
    push_to_mqtt: Optional[bool] = None
    mqtt_topic: Optional[str] = None


class InferenceTaskResponse(BaseModel):
    """推理任务响应模型"""
    id: int
    name: str
    description: Optional[str]
    task_type: str
    model_id: int
    stream_id: int
    status: str
    priority: str
    batch_size: int
    inference_frequency: int
    current_frame: Optional[int] = 0
    fps: Optional[float] = 0.0
    avg_inference_time_ms: Optional[float] = 0.0
    save_results: bool
    push_to_mqtt: bool
    mqtt_topic: Optional[str]
    created_at: datetime
    updated_at: datetime
    started_at: Optional[datetime]
    completed_at: Optional[datetime]
    creator_id: int
    
    class Config:
        from_attributes = True


class InferenceResultResponse(BaseModel):
    """推理结果响应模型"""
    id: int
    task_id: int
    frame_id: int
    timestamp: float
    inference_time_ms: float
    result_data: Dict[str, Any]
    processed_frame_path: Optional[str]
    object_count: int
    confidence_score: Optional[float]
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True


class InferenceVisualizationResponse(BaseModel):
    """推理结果可视化响应模型"""
    id: int
    inference_result_id: int
    visualization_type: str
    data: Dict[str, Any]
    thumbnail_path: Optional[str]
    full_image_path: Optional[str]
    created_at: datetime
    
    class Config:
        from_attributes = True


class ResultAggregationResponse(BaseModel):
    """推理结果聚合统计响应模型"""
    id: int
    task_id: int
    timestamp: datetime
    time_window_seconds: int
    total_objects: int
    object_type_counts: Dict[str, int]
    avg_confidence: float
    inference_count: int
    avg_inference_time_ms: float
    
    class Config:
        from_attributes = True


class InferenceResultDetailResponse(BaseModel):
    """推理结果详情响应模型（包含可视化数据）"""
    result: InferenceResultResponse
    visualizations: List[InferenceVisualizationResponse]


class InferenceResultListQuery(BaseModel):
    """推理结果列表查询参数模型"""
    skip: int = Field(0, ge=0)
    limit: int = Field(100, ge=1, le=100)
    task_id: Optional[int] = None
    frame_id: Optional[int] = None
    start_timestamp: Optional[float] = None
    end_timestamp: Optional[float] = None
    min_confidence: Optional[float] = None
    object_type: Optional[str] = None


class VisualizationCreate(BaseModel):
    """创建可视化数据请求模型"""
    inference_result_id: int
    visualization_type: str
    data: Dict[str, Any]
    thumbnail_path: Optional[str] = None
    full_image_path: Optional[str] = None


class ResultSearchRequest(BaseModel):
    """推理结果搜索请求模型"""
    task_ids: Optional[List[int]] = None
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
    object_types: Optional[List[str]] = None
    confidence_range: Optional[Dict[str, float]] = None  # {"min": 0.5, "max": 1.0}
    object_count_range: Optional[Dict[str, int]] = None  # {"min": 1, "max": 10}
    skip: int = 0
    limit: int = 100


class InferenceTaskStatistics(BaseModel):
    """推理任务统计信息模型"""
    task_id: int
    total_frames_processed: int
    success_frames: int
    failed_frames: int
    avg_fps: float
    avg_inference_time_ms: float
    current_status: str
    active_since: Optional[datetime]


class InferenceTaskListQuery(BaseModel):
    """推理任务列表查询参数模型"""
    skip: int = Field(0, ge=0)
    limit: int = Field(100, ge=1, le=100)
    status: Optional[str] = None
    task_type: Optional[str] = None
    model_id: Optional[int] = None
    stream_id: Optional[int] = None
    search: Optional[str] = None


class TaskControlRequest(BaseModel):
    """任务控制请求模型"""
    action: str = Field(..., description="Action to perform: start, pause, resume, stop")
    

class TaskPerformanceResponse(BaseModel):
    """任务性能指标响应模型"""
    task_id: int
    cpu_usage: float
    gpu_usage: Optional[float] = None
    memory_usage_mb: float
    gpu_memory_usage_mb: Optional[float] = None
    fps: float
    inference_time_ms: float
    queue_size: int