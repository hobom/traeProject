from pydantic import BaseModel, Field, ConfigDict
from typing import List, Optional, Dict, Any
from datetime import datetime
from enum import Enum

from models.alert import AlertLevel, AlertStatus, NotificationMethod


class AlertRuleBase(BaseModel):
    """告警规则基础模型"""
    name: str = Field(..., description="告警规则名称", min_length=1, max_length=200)
    description: Optional[str] = Field(None, description="告警规则描述", max_length=500)
    task_id: Optional[int] = Field(None, description="关联的推理任务ID")
    rule_type: str = Field(..., description="规则类型", min_length=1, max_length=50)
    condition: str = Field(..., description="条件表达式或逻辑", min_length=1)
    threshold: float = Field(0.0, description="阈值")
    alert_level: AlertLevel = Field(..., description="告警级别")
    notification_methods: List[NotificationMethod] = Field(
        default_factory=list,
        description="通知方式列表"
    )
    enabled: bool = Field(True, description="是否启用")


class AlertRuleCreate(AlertRuleBase):
    """创建告警规则的请求模型"""
    pass


class AlertRuleUpdate(BaseModel):
    """更新告警规则的请求模型"""
    name: Optional[str] = Field(None, description="告警规则名称", min_length=1, max_length=200)
    description: Optional[str] = Field(None, description="告警规则描述", max_length=500)
    task_id: Optional[int] = Field(None, description="关联的推理任务ID")
    rule_type: Optional[str] = Field(None, description="规则类型", min_length=1, max_length=50)
    condition: Optional[str] = Field(None, description="条件表达式或逻辑", min_length=1)
    threshold: Optional[float] = Field(None, description="阈值")
    alert_level: Optional[AlertLevel] = Field(None, description="告警级别")
    notification_methods: Optional[List[NotificationMethod]] = Field(
        None,
        description="通知方式列表"
    )
    enabled: Optional[bool] = Field(None, description="是否启用")


class AlertRuleResponse(AlertRuleBase):
    """告警规则响应模型"""
    model_config = ConfigDict(from_attributes=True)
    
    id: int = Field(..., description="规则ID")
    creator_id: int = Field(..., description="创建者ID")
    created_at: datetime = Field(..., description="创建时间")
    updated_at: datetime = Field(..., description="更新时间")
    # 关联信息
    alert_count: Optional[int] = Field(0, description="触发的告警数量")


class AlertBase(BaseModel):
    """告警基础模型"""
    title: str = Field(..., description="告警标题", min_length=1, max_length=200)
    message: str = Field(..., description="告警消息", min_length=1)
    level: AlertLevel = Field(..., description="告警级别")
    rule_id: Optional[int] = Field(None, description="关联的规则ID")
    task_id: Optional[int] = Field(None, description="关联的任务ID")
    trigger_data: Optional[str] = Field(None, description="触发数据（JSON格式）")


class AlertCreate(AlertBase):
    """创建告警的请求模型"""
    pass


class AlertUpdate(BaseModel):
    """更新告警的请求模型"""
    status: Optional[AlertStatus] = Field(None, description="告警状态")
    handled_by: Optional[int] = Field(None, description="处理人ID")
    resolution_notes: Optional[str] = Field(None, description="解决说明", max_length=1000)


class AlertResponse(AlertBase):
    """告警响应模型"""
    model_config = ConfigDict(from_attributes=True)
    
    id: int = Field(..., description="告警ID")
    status: AlertStatus = Field(..., description="告警状态")
    created_at: datetime = Field(..., description="创建时间")
    updated_at: datetime = Field(..., description="更新时间")
    handled_by: Optional[int] = Field(None, description="处理人ID")
    resolution_notes: Optional[str] = Field(None, description="解决说明")
    # 关联信息
    notification_count: Optional[int] = Field(0, description="发送的通知数量")


class NotificationBase(BaseModel):
    """通知基础模型"""
    alert_id: int = Field(..., description="关联的告警ID")
    method: NotificationMethod = Field(..., description="通知方式")
    recipient: str = Field(..., description="接收者", min_length=1, max_length=200)
    content: Optional[str] = Field(None, description="通知内容")


class NotificationCreate(NotificationBase):
    """创建通知的请求模型"""
    pass


class NotificationResponse(NotificationBase):
    """通知响应模型"""
    model_config = ConfigDict(from_attributes=True)
    
    id: int = Field(..., description="通知ID")
    status: str = Field(..., description="通知状态")
    created_at: datetime = Field(..., description="创建时间")
    sent_at: Optional[datetime] = Field(None, description="发送时间")
    error_message: Optional[str] = Field(None, description="错误信息")


class AlertStatistics(BaseModel):
    """告警统计信息"""
    total_alerts: int = Field(..., description="总告警数")
    level_counts: Dict[AlertLevel, int] = Field(..., description="各级别告警数量")
    status_counts: Dict[AlertStatus, int] = Field(..., description="各状态告警数量")
    start_time: Optional[datetime] = Field(None, description="统计开始时间")
    end_time: Optional[datetime] = Field(None, description="统计结束时间")


class NotificationConfigUpdate(BaseModel):
    """更新用户通知配置的请求模型"""
    preferred_methods: List[NotificationMethod] = Field(
        default_factory=list,
        description="优先通知方式"
    )
    email_enabled: bool = Field(True, description="是否启用邮件通知")
    sms_enabled: bool = Field(True, description="是否启用短信通知")
    wechat_enabled: bool = Field(True, description="是否启用微信通知")
    alert_level_filter: List[AlertLevel] = Field(
        default_factory=lambda: [AlertLevel.CRITICAL, AlertLevel.HIGH],
        description="需要通知的告警级别"
    )
    quiet_hours_start: Optional[int] = Field(None, description="安静时段开始（24小时制）")
    quiet_hours_end: Optional[int] = Field(None, description="安静时段结束（24小时制）")


class AlertHistoryQuery(BaseModel):
    """告警历史查询参数"""
    start_time: Optional[datetime] = Field(None, description="开始时间")
    end_time: Optional[datetime] = Field(None, description="结束时间")
    levels: Optional[List[AlertLevel]] = Field(None, description="告警级别列表")
    statuses: Optional[List[AlertStatus]] = Field(None, description="告警状态列表")
    task_ids: Optional[List[int]] = Field(None, description="任务ID列表")
    rule_ids: Optional[List[int]] = Field(None, description="规则ID列表")
    page: int = Field(1, description="页码", ge=1)
    page_size: int = Field(20, description="每页数量", ge=1, le=100)


class AlertRuleTest(BaseModel):
    """测试告警规则的请求模型"""
    rule_id: int = Field(..., description="规则ID")
    test_data: Dict[str, Any] = Field(..., description="测试数据")


class AlertRuleTestResponse(BaseModel):
    """测试告警规则的响应模型"""
    triggered: bool = Field(..., description="是否触发")
    evaluation_details: Dict[str, Any] = Field(..., description="评估详情")
    alert_sample: Optional[Dict[str, Any]] = Field(None, description="告警示例数据")