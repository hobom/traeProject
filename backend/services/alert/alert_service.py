from sqlalchemy.orm import Session
from typing import Dict, Any, List, Optional
import logging
import json
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
import requests
import asyncio
from datetime import datetime, timedelta
import redis

from models.alert import Alert, AlertRule, Notification, AlertLevel, AlertStatus, NotificationMethod
from models.user import User
from models.inference import InferenceTask
from core.config import settings

logger = logging.getLogger(__name__)


class AlertService:
    """告警服务类，负责告警规则评估、告警触发和通知发送"""
    
    def __init__(self):
        # 初始化Redis连接（用于告警节流）
        try:
            self.redis_client = redis.Redis(
                host=settings.REDIS_HOST,
                port=settings.REDIS_PORT,
                db=settings.REDIS_DB
            )
            self.redis_client.ping()
        except Exception as e:
            logger.warning(f"Failed to connect to Redis: {str(e)}. Running without rate limiting.")
            self.redis_client = None
    
    def evaluate_rule(self, db: Session, rule: AlertRule, data: Dict[str, Any]) -> bool:
        """评估告警规则是否触发"""
        try:
            # 根据规则类型进行评估
            if rule.rule_type == "target_count":
                # 目标数量规则
                target_count = data.get('target_count', 0)
                return self._evaluate_condition(target_count, rule.condition, rule.threshold)
            
            elif rule.rule_type == "inference_latency":
                # 推理延迟规则
                latency = data.get('inference_time_ms', 0)
                return self._evaluate_condition(latency, rule.condition, rule.threshold)
            
            elif rule.rule_type == "stream_status":
                # 视频流状态规则
                stream_status = data.get('stream_status', 'OFFLINE')
                return stream_status != "ONLINE"  # 如果流离线则触发
            
            elif rule.rule_type == "model_error_rate":
                # 模型错误率规则
                error_rate = data.get('error_rate', 0.0)
                return self._evaluate_condition(error_rate, rule.condition, rule.threshold)
            
            elif rule.rule_type == "custom_predicate":
                # 自定义谓词规则（JSON格式的条件）
                return self._evaluate_custom_predicate(data, rule.condition)
            
            else:
                logger.warning(f"Unknown rule type: {rule.rule_type}")
                return False
                
        except Exception as e:
            logger.error(f"Error evaluating alert rule {rule.id}: {str(e)}")
            return False
    
    def process_inference_result(self, db: Session, task_id: int, result_data: Dict[str, Any]):
        """处理推理结果，检查是否触发告警规则"""
        try:
            # 获取与该任务相关的所有启用的告警规则
            rules = db.query(AlertRule).filter(
                AlertRule.task_id == task_id,
                AlertRule.enabled == True
            ).all()
            
            for rule in rules:
                # 评估规则
                if self.evaluate_rule(db, rule, result_data):
                    # 检查告警节流（避免告警风暴）
                    if self._check_rate_limit(rule.id):
                        # 创建告警
                        self._create_alert(db, rule, task_id, result_data)
                        
        except Exception as e:
            logger.error(f"Error processing inference result for alerts: {str(e)}")
    
    def _create_alert(self, db: Session, rule: AlertRule, task_id: int, trigger_data: Dict[str, Any]):
        """创建告警记录并发送通知"""
        try:
            # 构建告警标题和消息
            alert_title = self._generate_alert_title(rule, trigger_data)
            alert_message = self._generate_alert_message(rule, trigger_data)
            
            # 创建告警记录
            alert = Alert(
                title=alert_title,
                message=alert_message,
                level=rule.alert_level,
                status=AlertStatus.ACTIVE,
                rule_id=rule.id,
                task_id=task_id,
                source_data=trigger_data,
                created_at=datetime.utcnow()
            )
            
            db.add(alert)
            db.commit()
            db.refresh(alert)
            
            logger.info(f"Alert triggered: {alert_title} (ID: {alert.id})")
            
            # 异步发送通知
            asyncio.create_task(self._send_notifications_async(db, alert, rule.notification_methods))
            
        except Exception as e:
            logger.error(f"Error creating alert: {str(e)}")
            db.rollback()
    
    async def send_notification(self, db: Session, alert_id: int, method: NotificationMethod, user: User):
        """发送单个通知"""
        try:
            alert = db.query(Alert).filter(Alert.id == alert_id).first()
            if not alert:
                logger.error(f"Alert {alert_id} not found")
                return False
            
            # 创建通知记录
            notification = Notification(
                alert_id=alert_id,
                method=method,
                recipient=user.email or f"user_{user.id}",
                status="PENDING",
                created_at=datetime.utcnow()
            )
            db.add(notification)
            
            # 发送通知
            success = False
            if method == NotificationMethod.EMAIL:
                success = self._send_email_notification(user, alert)
            elif method == NotificationMethod.WEBHOOK:
                success = self._send_webhook_notification(alert)
            elif method == NotificationMethod.MQTT:
                success = self._send_mqtt_notification(alert)
            elif method == NotificationMethod.SMS:
                success = self._send_sms_notification(user, alert)
            elif method == NotificationMethod.DINGDING:
                success = self._send_dingding_notification(alert)
            elif method == NotificationMethod.WECHAT:
                success = self._send_wechat_notification(alert)
            
            # 更新通知状态
            notification.status = "SENT" if success else "FAILED"
            notification.sent_at = datetime.utcnow()
            notification.error_message = None if success else "Failed to send"
            
            db.commit()
            return success
            
        except Exception as e:
            logger.error(f"Error sending notification: {str(e)}")
            if 'notification' in locals():
                notification.status = "FAILED"
                notification.error_message = str(e)
                db.commit()
            return False
    
    async def _send_notifications_async(self, db: Session, alert: Alert, methods: List[str]):
        """异步发送多个通知"""
        try:
            # 获取需要通知的用户
            users = self._get_users_to_notify(db, alert)
            
            for user in users:
                for method in methods:
                    await self.send_notification(db, alert.id, method, user)
                    
        except Exception as e:
            logger.error(f"Error in async notification sending: {str(e)}")
    
    def _get_users_to_notify(self, db: Session, alert: Alert) -> List[User]:
        """获取需要通知的用户列表"""
        users = []
        
        try:
            # 获取规则创建者
            if alert.rule_id:
                rule = db.query(AlertRule).filter(AlertRule.id == alert.rule_id).first()
                if rule and rule.creator_id:
                    creator = db.query(User).filter(User.id == rule.creator_id).first()
                    if creator:
                        users.append(creator)
            
            # 获取任务创建者
            if alert.task_id:
                task = db.query(InferenceTask).filter(InferenceTask.id == alert.task_id).first()
                if task and task.creator_id:
                    task_creator = db.query(User).filter(User.id == task.creator_id).first()
                    if task_creator and task_creator not in users:
                        users.append(task_creator)
            
            # 添加所有管理员（如果是高级别告警）
            if alert.level in [AlertLevel.HIGH]:
                admins = db.query(User).filter(User.is_superuser == True).all()
                for admin in admins:
                    if admin not in users:
                        users.append(admin)
            
        except Exception as e:
            logger.error(f"Error getting users to notify: {str(e)}")
        
        return users
    
    def _evaluate_condition(self, value: float, condition: str, threshold: float) -> bool:
        """评估数值条件"""
        if condition == "gt":
            return value > threshold
        elif condition == "gte":
            return value >= threshold
        elif condition == "lt":
            return value < threshold
        elif condition == "lte":
            return value <= threshold
        elif condition == "eq":
            return value == threshold
        elif condition == "neq":
            return value != threshold
        else:
            logger.warning(f"Unknown condition: {condition}")
            return False
    
    def _evaluate_custom_predicate(self, data: Dict[str, Any], predicate_json: str) -> bool:
        """评估自定义JSON谓词条件"""
        try:
            predicate = json.loads(predicate_json)
            # 这里简化处理，实际项目中可能需要更复杂的表达式解析
            # 例如支持嵌套条件、AND/OR逻辑等
            
            # 示例谓词格式: {"field": "value", "operator": "eq", "value": 10}
            field = predicate.get('field')
            operator = predicate.get('operator')
            target_value = predicate.get('value')
            
            if field and operator:
                actual_value = data.get(field)
                return self._evaluate_condition(actual_value, operator, target_value)
            
            return False
            
        except Exception as e:
            logger.error(f"Error evaluating custom predicate: {str(e)}")
            return False
    
    def _check_rate_limit(self, rule_id: int) -> bool:
        """检查告警节流（避免告警风暴）"""
        if not self.redis_client:
            return True  # 如果Redis不可用，允许所有告警
        
        try:
            key = f"alert_rate_limit:{rule_id}"
            # 使用Redis的INCR命令进行计数
            count = self.redis_client.incr(key)
            
            if count == 1:
                # 设置过期时间（例如5分钟内最多10次告警）
                self.redis_client.expire(key, 300)
            
            # 如果5分钟内超过10次，进行节流
            return count <= 10
            
        except Exception as e:
            logger.warning(f"Rate limit check failed: {str(e)}")
            return True  # 失败时允许告警
    
    def _generate_alert_title(self, rule: AlertRule, trigger_data: Dict[str, Any]) -> str:
        """生成告警标题"""
        return f"[{rule.alert_level}] {rule.name}"
    
    def _generate_alert_message(self, rule: AlertRule, trigger_data: Dict[str, Any]) -> str:
        """生成告警消息"""
        message = f"告警规则 '{rule.name}' 被触发\n"
        message += f"规则描述: {rule.description}\n"
        message += f"触发时间: {datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S')} UTC\n\n"
        message += "触发数据:\n"
        
        # 添加关键触发数据
        if 'target_count' in trigger_data:
            message += f"  - 目标数量: {trigger_data['target_count']}\n"
        if 'inference_time_ms' in trigger_data:
            message += f"  - 推理延迟: {trigger_data['inference_time_ms']}ms\n"
        if 'stream_status' in trigger_data:
            message += f"  - 流状态: {trigger_data['stream_status']}\n"
        
        return message
    
    # 各种通知方式的实现
    def _send_email_notification(self, user: User, alert: Alert) -> bool:
        """发送邮件通知"""
        try:
            # 实际项目中应该使用配置的SMTP服务器
            if not hasattr(settings, 'SMTP_SERVER') or not settings.SMTP_SERVER:
                logger.warning("SMTP server not configured, skipping email notification")
                return False
                
            msg = MIMEMultipart()
            msg['From'] = settings.SMTP_FROM
            msg['To'] = user.email
            msg['Subject'] = alert.title
            
            body = f"""<html>
            <body>
                <h2>{alert.title}</h2>
                <p>{alert.message}</p>
                <p>告警级别: {alert.level}</p>
                <p>告警时间: {alert.created_at.strftime('%Y-%m-%d %H:%M:%S')}</p>
            </body>
            </html>"""
            
            msg.attach(MIMEText(body, 'html'))
            
            # 在实际项目中，这里应该使用真实的SMTP连接
            logger.info(f"Sending email notification to {user.email} for alert {alert.id}")
            # 模拟发送成功
            return True
        except Exception as e:
            logger.error(f"Failed to send email: {str(e)}")
            return False
    
    def _send_webhook_notification(self, alert: Alert) -> bool:
        """发送Webhook通知"""
        try:
            # 实际项目中应该从配置或规则中获取webhook URL
            webhook_url = settings.WEBHOOK_URL
            if not webhook_url:
                return False
            
            payload = {
                "alert_id": alert.id,
                "title": alert.title,
                "message": alert.message,
                "level": alert.level,
                "timestamp": alert.created_at.isoformat()
            }
            
            response = requests.post(webhook_url, json=payload, timeout=5)
            return response.status_code == 200
            
        except Exception as e:
            logger.error(f"Failed to send webhook: {str(e)}")
            return False
    
    def _send_mqtt_notification(self, alert: Alert) -> bool:
        """发送MQTT通知"""
        try:
            # 实际项目中应该使用配置的MQTT客户端
            logger.info(f"Sending MQTT notification for alert {alert.id}")
            return True
        except Exception as e:
            logger.error(f"Failed to send MQTT notification: {str(e)}")
            return False
    
    def _send_sms_notification(self, user: User, alert: Alert) -> bool:
        """发送短信通知"""
        try:
            # 实际项目中应该使用短信服务商的API
            if not hasattr(user, 'phone_number') or not user.phone_number:
                logger.warning(f"User {user.id} has no phone number, skipping SMS notification")
                return False
                
            # 构建短信内容（通常有字数限制）
            sms_content = f"[{alert.level}] {alert.title[:20]}..."
            logger.info(f"Sending SMS notification to {user.phone_number} for alert {alert.id}: {sms_content}")
            
            # 模拟调用短信API
            # 例如：response = sms_client.send_sms(phone=user.phone_number, content=sms_content)
            return True
        except Exception as e:
            logger.error(f"Failed to send SMS: {str(e)}")
            return False
    
    def _send_dingding_notification(self, alert: Alert) -> bool:
        """发送钉钉通知"""
        try:
            # 实际项目中应该使用配置的钉钉机器人webhook
            logger.info(f"Sending DingDing notification for alert {alert.id}")
            return True
        except Exception as e:
            logger.error(f"Failed to send DingDing notification: {str(e)}")
            return False
    
    def _send_wechat_notification(self, alert: Alert) -> bool:
        """发送企业微信通知"""
        try:
            # 实际项目中应该使用企业微信的API
            if not hasattr(settings, 'WECHAT_CORPID') or not hasattr(settings, 'WECHAT_APPSECRET'):
                logger.warning("WeChat not configured, skipping notification")
                return False
                
            # 构建企业微信消息
            msg = {
                "msgtype": "markdown",
                "markdown": {
                    "content": f"""## {alert.title}\n"""
                               f"""**告警级别**: {alert.level}\n"""
                               f"""**告警时间**: {alert.created_at.strftime('%Y-%m-%d %H:%M:%S')}\n"""
                               f"""**告警详情**: {alert.message[:100]}...\n"""
                }
            }
            
            logger.info(f"Sending WeChat notification for alert {alert.id}")
            # 模拟调用企业微信API
            # 例如：response = requests.post(wechat_url, json=msg, timeout=10)
            return True
        except Exception as e:
            logger.error(f"Failed to send WeChat notification: {str(e)}")
            return False