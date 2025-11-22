"""任务相关数据模型"""
import uuid
from datetime import datetime
from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, Text, Enum as SQLEnum
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
import enum

from db.base_class import Base


class TaskStatus(str, enum.Enum):
    """任务状态枚举"""
    PENDING = "PENDING"        # 等待执行
    RECEIVED = "RECEIVED"      # 已接收
    STARTED = "STARTED"        # 已开始执行
    SUCCESS = "SUCCESS"        # 成功完成
    FAILURE = "FAILURE"        # 执行失败
    RETRY = "RETRY"            # 正在重试
    REVOKED = "REVOKED"        # 已取消
    TIMEOUT = "TIMEOUT"        # 超时
    QUEUED = "QUEUED"          # 已入队
    SCHEDULED = "SCHEDULED"    # 已调度


class TaskType(str, enum.Enum):
    """任务类型枚举"""
    MODEL_INFERENCE = "MODEL_INFERENCE"         # 模型推理任务
    MODEL_OPTIMIZATION = "MODEL_OPTIMIZATION"   # 模型优化任务
    MODEL_TEST = "MODEL_TEST"                   # 模型测试任务
    VIDEO_PROCESSING = "VIDEO_PROCESSING"       # 视频处理任务
    VIDEO_INFERENCE = "VIDEO_INFERENCE"         # 视频推理任务
    BATCH_INFERENCE = "BATCH_INFERENCE"         # 批量推理任务
    DATA_EXPORT = "DATA_EXPORT"                 # 数据导出任务
    SYSTEM_MONITORING = "SYSTEM_MONITORING"     # 系统监控任务
    MODEL_HEALTH = "MODEL_HEALTH"               # 模型健康检查任务
    DATABASE_CLEANUP = "DATABASE_CLEANUP"       # 数据库清理任务
    USER_DATA_CLEANUP = "USER_DATA_CLEANUP"     # 用户数据清理任务
    OTHER = "OTHER"                             # 其他任务


class Task(Base):
    """任务数据模型
    
    该模型用于记录系统中的各种任务，包括模型推理、视频处理等，
    便于任务跟踪、状态管理和历史记录查询。
    """
    __tablename__ = "tasks"
    
    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    """主键ID"""
    
    task_id = Column(UUID(as_uuid=True), unique=True, index=True, nullable=False, default=uuid.uuid4)
    """任务唯一标识，对应Celery任务ID"""
    
    name = Column(String(255), nullable=False, index=True)
    """任务名称"""
    
    type = Column(SQLEnum(TaskType), nullable=False, index=True)
    """任务类型"""
    
    status = Column(SQLEnum(TaskStatus), nullable=False, default=TaskStatus.PENDING, index=True)
    """任务状态"""
    
    progress = Column(Integer, default=0)
    """任务进度 (0-100)"""
    
    input_params = Column(Text, nullable=True)
    """任务输入参数（JSON格式）"""
    
    result = Column(Text, nullable=True)
    """任务结果（JSON格式）"""
    
    error = Column(Text, nullable=True)
    """错误信息"""
    
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    """所属用户ID"""
    
    model_id = Column(Integer, ForeignKey("models.id"), nullable=True, index=True)
    """关联的模型ID（如适用）"""
    
    video_source_id = Column(Integer, ForeignKey("video_sources.id"), nullable=True, index=True)
    """关联的视频源ID（如适用）"""
    
    queue_name = Column(String(100), nullable=True, default="default")
    """任务队列名称"""
    
    priority = Column(Integer, default=0)
    """任务优先级"""
    
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False, index=True)
    """创建时间"""
    
    started_at = Column(DateTime, nullable=True)
    """开始执行时间"""
    
    completed_at = Column(DateTime, nullable=True, index=True)
    """完成时间"""
    
    duration = Column(Integer, nullable=True)
    """执行时长（秒）"""
    
    # 关系定义
    user = relationship("User", back_populates="tasks")
    """关联的用户"""
    
    model = relationship("Model", back_populates="tasks")
    """关联的模型"""
    
    video_source = relationship("VideoSource", back_populates="tasks")
    """关联的视频源"""
    
    def __repr__(self):
        return f"<Task(id={self.id}, task_id={self.task_id}, name={self.name}, status={self.status})>"


class TaskHistory(Base):
    """任务历史记录模型
    
    用于记录任务状态变更历史，便于审计和问题排查。
    """
    __tablename__ = "task_history"
    
    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    """主键ID"""
    
    task_id = Column(UUID(as_uuid=True), nullable=False, index=True)
    """关联的任务ID"""
    
    status = Column(SQLEnum(TaskStatus), nullable=False, index=True)
    """状态"""
    
    progress = Column(Integer, default=0)
    """进度"""
    
    message = Column(Text, nullable=True)
    """状态变更消息"""
    
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    """创建时间"""
    
    def __repr__(self):
        return f"<TaskHistory(id={self.id}, task_id={self.task_id}, status={self.status}, created_at={self.created_at})>"


class TaskStatistics(Base):
    """任务统计模型
    
    用于存储任务执行的统计信息，如平均执行时间、成功率等。
    """
    __tablename__ = "task_statistics"
    
    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    """主键ID"""
    
    task_type = Column(SQLEnum(TaskType), nullable=False, unique=True, index=True)
    """任务类型"""
    
    total_tasks = Column(Integer, default=0)
    """总任务数"""
    
    successful_tasks = Column(Integer, default=0)
    """成功任务数"""
    
    failed_tasks = Column(Integer, default=0)
    """失败任务数"""
    
    avg_duration = Column(Integer, default=0)
    """平均执行时长（秒）"""
    
    min_duration = Column(Integer, default=0)
    """最小执行时长（秒）"""
    
    max_duration = Column(Integer, default=0)
    """最大执行时长（秒）"""
    
    last_updated = Column(DateTime, default=datetime.utcnow, nullable=False)
    """最后更新时间"""
    
    def __repr__(self):
        return f"<TaskStatistics(type={self.task_type}, total={self.total_tasks}, success={self.successful_tasks})>"