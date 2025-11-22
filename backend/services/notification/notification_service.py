from sqlalchemy.orm import Session
from typing import Dict, Any, List, Optional
import logging
import asyncio
from datetime import datetime

from models.alert import Notification, Alert, NotificationMethod
from models.user import User
from core.config import settings

logger = logging.getLogger(__name__)


class NotificationService:
    """通知服务类，负责管理和发送各类通知"""
    
    def __init__(self):
        # 初始化通知配置
        self.max_retries = 3
        self.retry_delay = 5  # 重试延迟（秒）
    
    async def send_notification(self, db: Session, notification_id: int) -> bool:
        """发送指定的通知"""
        try:
            notification = db.query(Notification).filter(
                Notification.id == notification_id
            ).first()
            
            if not notification:
                logger.error(f"Notification {notification_id} not found")
                return False
            
            if notification.is_sent:
                logger.warning(f"Notification {notification_id} already sent")
                return True
            
            # 根据通知方式调用相应的发送方法
            success = False
            for attempt in range(self.max_retries):
                if notification.method == NotificationMethod.EMAIL:
                    success = await self._send_email(
                        db, notification.alert_id, notification.receiver
                    )
                elif notification.method == NotificationMethod.SMS:
                    success = await self._send_sms(
                        db, notification.alert_id, notification.receiver
                    )
                elif notification.method == NotificationMethod.WEBHOOK:
                    success = await self._send_webhook(
                        db, notification.alert_id
                    )
                elif notification.method == NotificationMethod.MQTT:
                    success = await self._send_mqtt(
                        db, notification.alert_id
                    )
                elif notification.method == NotificationMethod.WECHAT:
                    success = await self._send_wechat(
                        db, notification.alert_id, notification.receiver
                    )
                elif notification.method == NotificationMethod.DINGDING:
                    success = await self._send_dingding(
                        db, notification.alert_id
                    )
                
                if success:
                    break
                
                logger.warning(f"Failed to send notification {notification_id} (attempt {attempt + 1}), retrying...")
                await asyncio.sleep(self.retry_delay)
            
            # 更新通知状态
            notification.is_sent = success
            notification.send_time = datetime.utcnow().timestamp() if success else None
            notification.error_message = "Failed after multiple attempts" if not success else None
            db.commit()
            
            logger.info(f"Notification {notification_id} {'sent successfully' if success else 'failed'}")
            return success
            
        except Exception as e:
            logger.error(f"Error sending notification {notification_id}: {str(e)}")
            # 更新错误信息
            try:
                notification = db.query(Notification).filter(
                    Notification.id == notification_id
                ).first()
                if notification:
                    notification.is_sent = False
                    notification.error_message = str(e)
                    db.commit()
            except:
                pass
            return False
    
    async def send_notifications_for_alert(self, db: Session, alert_id: int, methods: List[NotificationMethod], 
                                         recipients: List[str]) -> List[bool]:
        """为告警创建并发送多个通知"""
        try:
            # 验证告警是否存在
            alert = db.query(Alert).filter(Alert.id == alert_id).first()
            if not alert:
                logger.error(f"Alert {alert_id} not found for notification")
                return []
            
            results = []
            
            for method in methods:
                for recipient in recipients:
                    # 创建通知记录
                    notification = Notification(
                        alert_id=alert_id,
                        method=method,
                        receiver=recipient,
                        content=self._generate_notification_content(alert, method),
                        is_sent=False,
                        created_at=datetime.utcnow()
                    )
                    db.add(notification)
                
            db.commit()
            
            # 获取刚创建的通知
            new_notifications = db.query(Notification).filter(
                Notification.alert_id == alert_id,
                Notification.is_sent == False,
                Notification.created_at >= datetime.utcnow().replace(second=0, microsecond=0)
            ).all()
            
            # 异步发送所有通知
            tasks = [self.send_notification(db, notification.id) for notification in new_notifications]
            results = await asyncio.gather(*tasks)
            
            return results
            
        except Exception as e:
            logger.error(f"Error creating notifications for alert {alert_id}: {str(e)}")
            db.rollback()
            return []
    
    async def retry_failed_notifications(self, db: Session, limit: int = 10) -> int:
        """重试失败的通知"""
        try:
            # 获取失败的通知
            failed_notifications = db.query(Notification).filter(
                Notification.is_sent == False,
                Notification.error_message != None
            ).limit(limit).all()
            
            # 异步重试所有失败的通知
            tasks = [self.send_notification(db, notification.id) for notification in failed_notifications]
            results = await asyncio.gather(*tasks)
            
            success_count = sum(results)
            logger.info(f"Retried {len(results)} failed notifications, {success_count} succeeded")
            
            return success_count
            
        except Exception as e:
            logger.error(f"Error retrying failed notifications: {str(e)}")
            return 0
    
    def _generate_notification_content(self, alert: Alert, method: NotificationMethod) -> str:
        """根据通知方式生成不同格式的通知内容"""
        # 基础内容
        base_content = f"""告警通知
标题: {alert.title}
级别: {alert.level.value}
消息: {alert.message}
时间: {alert.created_at.strftime('%Y-%m-%d %H:%M:%S')}
ID: {alert.id}
"""
        
        # 根据不同的通知方式调整内容格式
        if method == NotificationMethod.EMAIL:
            # HTML格式的邮件内容
            return f"""<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <style>
        body {{ font-family: Arial, sans-serif; margin: 20px; }}
        .container {{ max-width: 600px; margin: 0 auto; padding: 20px; border: 1px solid #ddd; border-radius: 5px; }}
        .header {{ color: {'red' if alert.level.value == 'high' else 'orange' if alert.level.value == 'medium' else 'blue'}; }}
        .content {{ margin-top: 20px; }}
        .footer {{ margin-top: 20px; font-size: 12px; color: #666; }}
    </style>
</head>
<body>
    <div class="container">
        <h2 class="header">告警通知</h2>
        <div class="content">
            <p><strong>标题:</strong> {alert.title}</p>
            <p><strong>级别:</strong> {alert.level.value}</p>
            <p><strong>消息:</strong> {alert.message}</p>
            <p><strong>时间:</strong> {alert.created_at.strftime('%Y-%m-%d %H:%M:%S')}</p>
            <p><strong>ID:</strong> {alert.id}</p>
        </div>
        <div class="footer">
            <p>此邮件由系统自动发送，请勿回复。</p>
        </div>
    </div>
</body>
</html>"""
        
        elif method == NotificationMethod.SMS:
            # 短信格式（简洁）
            return f"告警:{alert.title[:20]} 级别:{alert.level.value} 查看详情请登录系统"
        
        elif method == NotificationMethod.WEBHOOK:
            # Webhook使用JSON格式
            import json
            return json.dumps({
                "event_type": "alert",
                "alert_id": alert.id,
                "title": alert.title,
                "level": alert.level.value,
                "message": alert.message,
                "timestamp": alert.created_at.isoformat(),
                "source_data": alert.source_data
            }, ensure_ascii=False)
        
        elif method == NotificationMethod.MQTT:
            # MQTT消息格式
            import json
            return json.dumps({
                "topic": "ai_system/alerts",
                "alert": {
                    "id": alert.id,
                    "title": alert.title,
                    "level": alert.level.value
                }
            })
        
        elif method == NotificationMethod.WECHAT:
            # 企业微信消息格式
            return f"""{{
    "msgtype": "markdown",
    "markdown": {{
        "content": "## 告警通知\n"
                    "**标题**: {alert.title}\n"
                    "**级别**: <font color=\"{'warning' if alert.level.value == 'high' else 'info'}\">{alert.level.value}</font>\n"
                    "**消息**: {alert.message}\n"
                    "**时间**: {alert.created_at.strftime('%Y-%m-%d %H:%M:%S')}\n"
    }}
}}"""
        
        elif method == NotificationMethod.DINGDING:
            # 钉钉消息格式
            return f"""{{
    "msgtype": "markdown",
    "markdown": {{
        "title": "{alert.title}",
        "text": "# 告警通知\n"
                "## {alert.title}\n"
                "**级别**: **{'🔴' if alert.level.value == 'high' else '🟠'}** {alert.level.value}\n"
                "**消息**: {alert.message}\n"
                "**时间**: {alert.created_at.strftime('%Y-%m-%d %H:%M:%S')}\n"
    }}
}}"""
        
        return base_content
    
    # 各种通知发送方法的具体实现
    async def _send_email(self, db: Session, alert_id: int, recipient: str) -> bool:
        """发送邮件通知"""
        try:
            # 检查配置
            if not hasattr(settings, 'SMTP_SERVER') or not settings.SMTP_SERVER:
                logger.warning("SMTP server not configured")
                return False
            
            # 实际项目中这里应该调用邮件服务
            logger.info(f"Sending email to {recipient} for alert {alert_id}")
            
            # 模拟发送
            return True
            
        except Exception as e:
            logger.error(f"Failed to send email: {str(e)}")
            return False
    
    async def _send_sms(self, db: Session, alert_id: int, recipient: str) -> bool:
        """发送短信通知"""
        try:
            # 检查手机号格式
            if not self._validate_phone(recipient):
                logger.error(f"Invalid phone number: {recipient}")
                return False
            
            # 实际项目中这里应该调用短信API
            logger.info(f"Sending SMS to {recipient} for alert {alert_id}")
            
            # 模拟发送
            return True
            
        except Exception as e:
            logger.error(f"Failed to send SMS: {str(e)}")
            return False
    
    async def _send_webhook(self, db: Session, alert_id: int) -> bool:
        """发送Webhook通知"""
        try:
            import requests
            
            # 检查配置
            if not hasattr(settings, 'WEBHOOK_URL') or not settings.WEBHOOK_URL:
                logger.warning("Webhook URL not configured")
                return False
            
            # 获取告警信息
            alert = db.query(Alert).filter(Alert.id == alert_id).first()
            if not alert:
                return False
            
            # 构建Webhook数据
            webhook_data = {
                "event": "alert.triggered",
                "data": {
                    "alert_id": alert.id,
                    "title": alert.title,
                    "level": alert.level.value,
                    "message": alert.message,
                    "created_at": alert.created_at.isoformat(),
                    "source_data": alert.source_data
                }
            }
            
            # 发送Webhook
            response = requests.post(
                settings.WEBHOOK_URL,
                json=webhook_data,
                headers={"Content-Type": "application/json"},
                timeout=10
            )
            
            return response.status_code == 200
            
        except Exception as e:
            logger.error(f"Failed to send webhook: {str(e)}")
            return False
    
    async def _send_mqtt(self, db: Session, alert_id: int) -> bool:
        """发送MQTT通知"""
        try:
            # 检查配置
            if not hasattr(settings, 'MQTT_BROKER') or not settings.MQTT_BROKER:
                logger.warning("MQTT broker not configured")
                return False
            
            # 实际项目中这里应该使用MQTT客户端
            logger.info(f"Sending MQTT message for alert {alert_id}")
            
            # 模拟发送
            return True
            
        except Exception as e:
            logger.error(f"Failed to send MQTT message: {str(e)}")
            return False
    
    async def _send_wechat(self, db: Session, alert_id: int, recipient: str) -> bool:
        """发送企业微信通知"""
        try:
            import requests
            
            # 检查配置
            if not hasattr(settings, 'WECHAT_CORPID') or not hasattr(settings, 'WECHAT_APPSECRET'):
                logger.warning("WeChat not configured")
                return False
            
            # 获取告警信息
            alert = db.query(Alert).filter(Alert.id == alert_id).first()
            if not alert:
                return False
            
            # 构建消息内容
            msg_data = {
                "touser": recipient,  # 企业微信用户ID
                "msgtype": "markdown",
                "markdown": {
                    "content": f"""## 告警通知\n"""
                               f"""**标题**: {alert.title}\n"""
                               f"""**级别**: <font color=\"{'warning' if alert.level.value == 'high' else 'info'}\">{alert.level.value}</font>\n"""
                               f"""**消息**: {alert.message}\n"""
                               f"""**时间**: {alert.created_at.strftime('%Y-%m-%d %H:%M:%S')}\n"""
                }
            }
            
            # 实际项目中这里应该调用企业微信API
            logger.info(f"Sending WeChat notification to {recipient} for alert {alert_id}")
            
            # 模拟发送
            return True
            
        except Exception as e:
            logger.error(f"Failed to send WeChat notification: {str(e)}")
            return False
    
    async def _send_dingding(self, db: Session, alert_id: int) -> bool:
        """发送钉钉通知"""
        try:
            import requests
            
            # 检查配置
            if not hasattr(settings, 'DINGDING_WEBHOOK') or not settings.DINGDING_WEBHOOK:
                logger.warning("DingDing webhook not configured")
                return False
            
            # 获取告警信息
            alert = db.query(Alert).filter(Alert.id == alert_id).first()
            if not alert:
                return False
            
            # 构建钉钉消息
            msg_data = {
                "msgtype": "markdown",
                "markdown": {
                    "title": alert.title,
                    "text": f"""# 告警通知\n"""
                            f"""## {alert.title}\n"""
                            f"""**级别**: **{'🔴' if alert.level.value == 'high' else '🟠'}** {alert.level.value}\n"""
                            f"""**消息**: {alert.message}\n"""
                            f"""**时间**: {alert.created_at.strftime('%Y-%m-%d %H:%M:%S')}\n"""
                }
            }
            
            # 发送钉钉通知
            response = requests.post(
                settings.DINGDING_WEBHOOK,
                json=msg_data,
                headers={"Content-Type": "application/json"},
                timeout=10
            )
            
            return response.status_code == 200
            
        except Exception as e:
            logger.error(f"Failed to send DingDing notification: {str(e)}")
            return False
    
    def _validate_phone(self, phone: str) -> bool:
        """验证手机号格式"""
        import re
        # 简单的手机号验证
        return bool(re.match(r'^1[3-9]\d{9}$', phone))
    
    def get_notification_statistics(self, db: Session, days: int = 7) -> Dict[str, Any]:
        """获取通知统计信息"""
        from datetime import timedelta
        
        try:
            # 计算时间范围
            end_date = datetime.utcnow()
            start_date = end_date - timedelta(days=days)
            
            # 查询统计数据
            total = db.query(Notification).filter(
                Notification.created_at >= start_date,
                Notification.created_at <= end_date
            ).count()
            
            sent = db.query(Notification).filter(
                Notification.created_at >= start_date,
                Notification.created_at <= end_date,
                Notification.is_sent == True
            ).count()
            
            failed = db.query(Notification).filter(
                Notification.created_at >= start_date,
                Notification.created_at <= end_date,
                Notification.is_sent == False
            ).count()
            
            # 按通知方式统计
            method_stats = {}
            for method in NotificationMethod:
                method_count = db.query(Notification).filter(
                    Notification.created_at >= start_date,
                    Notification.created_at <= end_date,
                    Notification.method == method
                ).count()
                method_stats[method.value] = method_count
            
            return {
                "time_range": {
                    "start": start_date.isoformat(),
                    "end": end_date.isoformat()
                },
                "total": total,
                "sent": sent,
                "failed": failed,
                "success_rate": (sent / total * 100) if total > 0 else 0,
                "method_statistics": method_stats
            }
            
        except Exception as e:
            logger.error(f"Error getting notification statistics: {str(e)}")
            return {
                "error": str(e),
                "total": 0,
                "sent": 0,
                "failed": 0,
                "success_rate": 0,
                "method_statistics": {}
            }