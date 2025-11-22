from sqlalchemy import Column, String, Text, Enum, Integer, ForeignKey, Boolean, Float, JSON
from sqlalchemy.orm import relationship
import enum
from .base import BaseModel


class AlertLevel(str, enum.Enum):
    """告警级别枚举"""
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class AlertStatus(str, enum.Enum):
    """告警状态枚举"""
    ACTIVE = "active"
    RESOLVED = "resolved"
    ACKNOWLEDGED = "acknowledged"


class NotificationMethod(str, enum.Enum):
    """通知方式枚举"""
    EMAIL = "email"
    SMS = "sms"
    WEBHOOK = "webhook"
    MQTT = "mqtt"
    WECHAT = "wechat"
    DINGDING = "dingding"


class AlertRule(BaseModel):
    """告警规则表"""
    __tablename__ = "alert_rules"
    
    name = Column(String(255), nullable=False)
    description = Column(Text)
    task_id = Column(Integer, ForeignKey("inference_tasks.id"), nullable=False)
    level = Column(Enum(AlertLevel), nullable=False)
    is_active = Column(Boolean, default=True)
    
    # 规则配置（JSON格式存储条件）
    rule_config = Column(JSON, nullable=False)  # 例如：{"condition": "object_count > 10", "object_type": "person"}
    
    # 通知配置
    notification_methods = Column(JSON, nullable=False)  # 存储通知方式列表
    notification_receivers = Column(JSON)  # 存储接收者信息
    
    # 关联关系
    task = relationship("InferenceTask", back_populates="alert_rules")
    alerts = relationship("Alert", back_populates="rule", cascade="all, delete-orphan")


class Alert(BaseModel):
    """告警记录表"""
    __tablename__ = "alerts"
    
    rule_id = Column(Integer, ForeignKey("alert_rules.id"), nullable=False)
    level = Column(Enum(AlertLevel), nullable=False)
    status = Column(Enum(AlertStatus), default=AlertStatus.ACTIVE)
    title = Column(String(255), nullable=False)
    message = Column(Text, nullable=False)
    source_data = Column(JSON)  # 触发告警的源数据
    
    # 关联关系
    rule = relationship("AlertRule", back_populates="alerts")
    notifications = relationship("Notification", back_populates="alert", cascade="all, delete-orphan")


class Notification(BaseModel):
    """通知记录表"""
    __tablename__ = "notifications"
    
    alert_id = Column(Integer, ForeignKey("alerts.id"), nullable=False)
    method = Column(Enum(NotificationMethod), nullable=False)
    receiver = Column(String(255), nullable=False)
    content = Column(Text, nullable=False)
    is_sent = Column(Boolean, default=False)
    send_time = Column(Float)  # 发送时间戳
    error_message = Column(Text)  # 发送失败的错误信息
    
    # 关联关系
    alert = relationship("Alert", back_populates="notifications")