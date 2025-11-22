"""任务相关的数据验证模型"""
from typing import List, Dict, Any, Optional, Union
from datetime import datetime
from pydantic import BaseModel, Field, validator
import uuid

from models.task import TaskStatus, TaskType


class TaskBase(BaseModel):
    """任务基础模型"""
    name: str = Field(..., min_length=1, max_length=255, description="任务名称")
    type: TaskType = Field(..., description="任务类型")
    priority: int = Field(0, ge=0, le=10, description="任务优先级")
    queue_name: str = Field("default", max_length=100, description="任务队列名称")


class TaskCreate(TaskBase):
    """任务创建模型"""
    user_id: int = Field(..., description="所属用户ID")
    model_id: Optional[int] = Field(None, description="关联的模型ID")
    video_source_id: Optional[int] = Field(None, description="关联的视频源ID")
    input_params: Optional[Dict[str, Any]] = Field(None, description="任务输入参数")


class TaskUpdate(BaseModel):
    """任务更新模型"""
    status: Optional[TaskStatus] = Field(None, description="任务状态")
    progress: Optional[int] = Field(None, ge=0, le=100, description="任务进度")
    result: Optional[Dict[str, Any]] = Field(None, description="任务结果")
    error: Optional[str] = Field(None, description="错误信息")
    completed_at: Optional[datetime] = Field(None, description="完成时间")
    duration: Optional[int] = Field(None, ge=0, description="执行时长（秒）")


class TaskResponse(TaskBase):
    """任务响应模型"""
    id: int = Field(..., description="主键ID")
    task_id: uuid.UUID = Field(..., description="任务唯一标识")
    status: TaskStatus = Field(..., description="任务状态")
    progress: int = Field(0, ge=0, le=100, description="任务进度")
    user_id: int = Field(..., description="所属用户ID")
    model_id: Optional[int] = Field(None, description="关联的模型ID")
    video_source_id: Optional[int] = Field(None, description="关联的视频源ID")
    created_at: datetime = Field(..., description="创建时间")
    started_at: Optional[datetime] = Field(None, description="开始执行时间")
    completed_at: Optional[datetime] = Field(None, description="完成时间")
    duration: Optional[int] = Field(None, description="执行时长（秒）")
    
    class Config:
        orm_mode = True


class TaskStatusResponse(BaseModel):
    """任务状态响应模型"""
    task_id: Union[str, uuid.UUID] = Field(..., description="任务ID")
    status: str = Field(..., description="任务状态")
    result: Optional[Any] = Field(None, description="任务结果")
    error: Optional[str] = Field(None, description="错误信息")
    traceback: Optional[str] = Field(None, description="错误堆栈")
    created_at: Optional[datetime] = Field(None, description="创建时间")
    completed_at: Optional[datetime] = Field(None, description="完成时间")


class TaskInfoResponse(TaskStatusResponse):
    """任务详细信息响应模型"""
    progress: float = Field(0, ge=0, le=100, description="任务进度")
    progress_metadata: Dict[str, Any] = Field(default_factory=dict, description="进度元数据")
    progress_updated_at: Optional[datetime] = Field(None, description="进度最后更新时间")


class TaskListItem(BaseModel):
    """任务列表项模型"""
    id: int = Field(..., description="主键ID")
    task_id: Union[str, uuid.UUID] = Field(..., description="任务唯一标识")
    name: str = Field(..., description="任务名称")
    type: TaskType = Field(..., description="任务类型")
    status: str = Field(..., description="任务状态")
    progress: float = Field(0, ge=0, le=100, description="任务进度")
    created_at: datetime = Field(..., description="创建时间")
    completed_at: Optional[datetime] = Field(None, description="完成时间")
    model_id: Optional[int] = Field(None, description="关联的模型ID")
    video_source_id: Optional[int] = Field(None, description="关联的视频源ID")
    user_id: Optional[int] = Field(None, description="所属用户ID（管理员接口使用）")


class TaskListResponse(BaseModel):
    """任务列表响应模型"""
    total: int = Field(..., description="总记录数")
    items: List[TaskListItem] = Field(..., description="任务列表项")
    skip: int = Field(..., ge=0, description="跳过的记录数")
    limit: int = Field(..., ge=1, description="返回的最大记录数")


class TaskProgressUpdate(BaseModel):
    """任务进度更新模型"""
    progress: float = Field(..., ge=0, le=100, description="进度百分比")
    metadata: Optional[Dict[str, Any]] = Field(default_factory=dict, description="附加元数据")
    
    @validator('progress')
    def validate_progress(cls, v):
        """验证进度值"""
        return round(v, 2)  # 保留两位小数


class TaskHistoryBase(BaseModel):
    """任务历史记录基础模型"""
    task_id: Union[str, uuid.UUID] = Field(..., description="关联的任务ID")
    status: TaskStatus = Field(..., description="状态")
    progress: int = Field(0, ge=0, le=100, description="进度")
    message: Optional[str] = Field(None, description="状态变更消息")


class TaskHistoryCreate(TaskHistoryBase):
    """任务历史记录创建模型"""
    pass


class TaskHistoryResponse(TaskHistoryBase):
    """任务历史记录响应模型"""
    id: int = Field(..., description="主键ID")
    created_at: datetime = Field(..., description="创建时间")
    
    class Config:
        orm_mode = True


class TaskStatisticsResponse(BaseModel):
    """任务统计响应模型"""
    task_type: TaskType = Field(..., description="任务类型")
    total_tasks: int = Field(..., ge=0, description="总任务数")
    successful_tasks: int = Field(..., ge=0, description="成功任务数")
    failed_tasks: int = Field(..., ge=0, description="失败任务数")
    avg_duration: float = Field(..., ge=0, description="平均执行时长（秒）")
    min_duration: int = Field(..., ge=0, description="最小执行时长（秒）")
    max_duration: int = Field(..., ge=0, description="最大执行时长（秒）")
    success_rate: float = Field(..., ge=0, le=100, description="成功率（%）")
    last_updated: datetime = Field(..., description="最后更新时间")
    
    class Config:
        orm_mode = True
    
    @validator('success_rate', pre=False, always=True)
    def calculate_success_rate(cls, v, values):
        """计算成功率"""
        total = values.get('total_tasks', 0)
        successful = values.get('successful_tasks', 0)
        if total > 0:
            return round((successful / total) * 100, 2)
        return 0.0


class TaskSummary(BaseModel):
    """任务摘要信息"""
    total_tasks: int = Field(..., ge=0, description="总任务数")
    status_counts: Dict[str, int] = Field(..., description="各状态任务数量")
    recent_tasks: List[TaskListItem] = Field(..., description="最近任务列表")


class TaskCancelRequest(BaseModel):
    """任务取消请求模型"""
    task_id: Union[str, uuid.UUID] = Field(..., description="要取消的任务ID")


class TaskCleanupRequest(BaseModel):
    """任务清理请求模型"""
    days: int = Field(7, ge=1, le=365, description="清理多少天前的任务")
    include_failed: bool = Field(False, description="是否包含失败任务")
    include_revoked: bool = Field(True, description="是否包含已取消任务")


class TaskCleanupResponse(BaseModel):
    """任务清理响应模型"""
    message: str = Field(..., description="操作消息")
    task_id: str = Field(..., description="清理任务ID")
    description: str = Field(..., description="清理描述")


class QueuePurgeRequest(BaseModel):
    """队列清空请求模型"""
    queue_name: str = Field("default", description="要清空的队列名称")


class QueuePurgeResponse(BaseModel):
    """队列清空响应模型"""
    purged: int = Field(..., description="清除的任务数量")
    queue: str = Field(..., description="队列名称")