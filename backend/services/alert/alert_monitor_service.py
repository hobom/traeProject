from sqlalchemy.orm import Session
from typing import Dict, Any, List, Optional
import logging
import asyncio
from datetime import datetime, timedelta
import threading
import time

from models.alert import AlertRule, Alert, AlertLevel, AlertStatus
from models.inference import InferenceTask, TaskStatus
from models.stream import StreamSource
from core.database import SessionLocal
from .alert_service import AlertService
from services.notification.notification_service import NotificationService

logger = logging.getLogger(__name__)


class AlertMonitorService:
    """告警监控服务，用于实时监控系统状态和推理任务"""
    
    def __init__(self):
        self.alert_service = AlertService()
        self.notification_service = NotificationService()
        self.monitor_thread = None
        self.running = False
        self.check_interval = 60  # 默认检查间隔（秒）
    
    def start(self):
        """启动告警监控服务"""
        if self.running:
            logger.warning("Alert monitor already running")
            return
        
        self.running = True
        self.monitor_thread = threading.Thread(target=self._monitor_loop)
        self.monitor_thread.daemon = True
        self.monitor_thread.start()
        
        logger.info("Alert monitoring service started")
    
    def stop(self):
        """停止告警监控服务"""
        if not self.running:
            logger.warning("Alert monitor not running")
            return
        
        self.running = False
        if self.monitor_thread:
            self.monitor_thread.join(timeout=5)
            logger.info("Alert monitoring service stopped")
    
    def _monitor_loop(self):
        """监控循环"""
        while self.running:
            try:
                # 执行各项监控检查
                db = SessionLocal()
                try:
                    self._check_long_running_tasks(db)
                    self._check_stream_sources(db)
                    self._check_system_resources(db)
                    self._check_failed_tasks(db)
                    self._check_model_usage(db)
                finally:
                    db.close()
                
            except Exception as e:
                logger.error(f"Error in monitor loop: {str(e)}")
            
            # 等待下一次检查
            for _ in range(self.check_interval):
                if not self.running:
                    break
                time.sleep(1)
    
    def _check_long_running_tasks(self, db: Session):
        """检查长时间运行的推理任务"""
        try:
            # 获取运行超过阈值的任务（例如：4小时）
            threshold_time = datetime.utcnow() - timedelta(hours=4)
            
            long_running_tasks = db.query(InferenceTask).filter(
                InferenceTask.status == TaskStatus.RUNNING,
                InferenceTask.created_at < threshold_time
            ).all()
            
            for task in long_running_tasks:
                # 检查是否已经为此任务创建过告警
                existing_alert = db.query(Alert).filter(
                    Alert.task_id == task.id,
                    Alert.status == AlertStatus.ACTIVE,
                    Alert.title.like("%长时间运行%")
                ).first()
                
                if not existing_alert:
                    # 创建告警
                    alert = Alert(
                        title=f"[系统] 任务 {task.id} 长时间运行",
                        message=f"推理任务 {task.name} (ID: {task.id}) 已运行超过 4 小时，可能存在问题。",
                        level=AlertLevel.MEDIUM,
                        status=AlertStatus.ACTIVE,
                        task_id=task.id,
                        source_data={
                            "task_id": task.id,
                            "task_name": task.name,
                            "running_time_hours": ((datetime.utcnow() - task.created_at).total_seconds() / 3600),
                            "created_at": task.created_at.isoformat()
                        },
                        created_at=datetime.utcnow()
                    )
                    
                    db.add(alert)
                    db.commit()
                    logger.info(f"Created alert for long running task {task.id}")
                    
                    # 异步发送通知
                    asyncio.run_coroutine_threadsafe(
                        self.notification_service.send_notifications_for_alert(
                            db,
                            alert.id,
                            ["email"],  # 默认通知方式
                            ["admin@example.com"]  # 默认接收者
                        ),
                        asyncio.get_event_loop()
                    )
                    
        except Exception as e:
            logger.error(f"Error checking long running tasks: {str(e)}")
            db.rollback()
    
    def _check_stream_sources(self, db: Session):
        """检查视频流源状态"""
        try:
            # 获取所有启用的流源
            active_streams = db.query(StreamSource).filter(
                StreamSource.is_active == True
            ).all()
            
            for stream in active_streams:
                # 检查流的最后活跃时间（假设StreamSource有last_active字段）
                if hasattr(stream, 'last_active') and stream.last_active:
                    # 如果超过5分钟没有活跃，认为流可能有问题
                    if datetime.utcnow() - stream.last_active > timedelta(minutes=5):
                        # 检查是否已有告警
                        existing_alert = db.query(Alert).filter(
                            Alert.title.like(f"%流 {stream.id} %"),
                            Alert.status == AlertStatus.ACTIVE
                        ).first()
                        
                        if not existing_alert:
                            # 创建告警
                            alert = Alert(
                                title=f"[系统] 流 {stream.id} 可能离线",
                                message=f"视频流 {stream.name} (ID: {stream.id}) 超过 5 分钟未活跃，可能已离线。",
                                level=AlertLevel.HIGH,
                                status=AlertStatus.ACTIVE,
                                source_data={
                                    "stream_id": stream.id,
                                    "stream_name": stream.name,
                                    "last_active": stream.last_active.isoformat(),
                                    "stream_url": stream.url
                                },
                                created_at=datetime.utcnow()
                            )
                            
                            db.add(alert)
                            db.commit()
                            logger.info(f"Created alert for inactive stream {stream.id}")
                            
                            # 异步发送通知
                            asyncio.run_coroutine_threadsafe(
                                self.notification_service.send_notifications_for_alert(
                                    db,
                                    alert.id,
                                    ["email", "sms"],  # 高优先级告警使用多种通知方式
                                    ["admin@example.com"]
                                ),
                                asyncio.get_event_loop()
                            )
                            
        except Exception as e:
            logger.error(f"Error checking stream sources: {str(e)}")
            db.rollback()
    
    def _check_system_resources(self, db: Session):
        """检查系统资源使用情况"""
        try:
            # 这里应该调用系统监控API或读取监控数据
            # 这里简化处理，模拟系统资源检查
            
            # 模拟CPU使用率过高的情况
            # 实际项目中，应该从系统监控服务获取真实数据
            system_metrics = self._get_system_metrics()
            
            if system_metrics["cpu_usage"] > 90:
                # 检查是否已有CPU告警
                existing_cpu_alert = db.query(Alert).filter(
                    Alert.title == "[系统] CPU使用率过高",
                    Alert.status == AlertStatus.ACTIVE
                ).first()
                
                if not existing_cpu_alert:
                    alert = Alert(
                        title="[系统] CPU使用率过高",
                        message=f"系统CPU使用率达到 {system_metrics['cpu_usage']}%，超过警戒线。",
                        level=AlertLevel.HIGH,
                        status=AlertStatus.ACTIVE,
                        source_data=system_metrics,
                        created_at=datetime.utcnow()
                    )
                    db.add(alert)
                    db.commit()
                    logger.info("Created alert for high CPU usage")
            
            # 检查内存使用率
            if system_metrics["memory_usage"] > 85:
                existing_memory_alert = db.query(Alert).filter(
                    Alert.title == "[系统] 内存使用率过高",
                    Alert.status == AlertStatus.ACTIVE
                ).first()
                
                if not existing_memory_alert:
                    alert = Alert(
                        title="[系统] 内存使用率过高",
                        message=f"系统内存使用率达到 {system_metrics['memory_usage']}%，超过警戒线。",
                        level=AlertLevel.MEDIUM,
                        status=AlertStatus.ACTIVE,
                        source_data=system_metrics,
                        created_at=datetime.utcnow()
                    )
                    db.add(alert)
                    db.commit()
                    logger.info("Created alert for high memory usage")
                    
        except Exception as e:
            logger.error(f"Error checking system resources: {str(e)}")
            db.rollback()
    
    def _check_failed_tasks(self, db: Session):
        """检查失败的推理任务"""
        try:
            # 获取最近1小时内失败的任务
            one_hour_ago = datetime.utcnow() - timedelta(hours=1)
            
            failed_tasks = db.query(InferenceTask).filter(
                InferenceTask.status == TaskStatus.ERROR,
                InferenceTask.updated_at >= one_hour_ago
            ).all()
            
            for task in failed_tasks:
                # 检查是否已经为此任务创建过告警
                existing_alert = db.query(Alert).filter(
                    Alert.task_id == task.id,
                    Alert.status == AlertStatus.ACTIVE,
                    Alert.title.like("%任务失败%")
                ).first()
                
                if not existing_alert:
                    # 创建告警
                    alert = Alert(
                        title=f"[系统] 任务 {task.id} 失败",
                        message=f"推理任务 {task.name} (ID: {task.id}) 执行失败。错误信息: {task.error_message[:200]}...",
                        level=AlertLevel.HIGH,
                        status=AlertStatus.ACTIVE,
                        task_id=task.id,
                        source_data={
                            "task_id": task.id,
                            "task_name": task.name,
                            "error_message": task.error_message,
                            "updated_at": task.updated_at.isoformat()
                        },
                        created_at=datetime.utcnow()
                    )
                    
                    db.add(alert)
                    db.commit()
                    logger.info(f"Created alert for failed task {task.id}")
                    
                    # 获取任务创建者信息，发送通知
                    if task.creator_id:
                        from models.user import User
                        user = db.query(User).filter(User.id == task.creator_id).first()
                        if user:
                            asyncio.run_coroutine_threadsafe(
                                self.notification_service.send_notifications_for_alert(
                                    db,
                                    alert.id,
                                    ["email"],
                                    [user.email]
                                ),
                                asyncio.get_event_loop()
                            )
                            
        except Exception as e:
            logger.error(f"Error checking failed tasks: {str(e)}")
            db.rollback()
    
    def _check_model_usage(self, db: Session):
        """检查模型使用情况"""
        try:
            # 统计每个模型的使用频率
            from sqlalchemy import func
            
            # 获取最近24小时内的模型使用统计
            one_day_ago = datetime.utcnow() - timedelta(days=1)
            
            model_stats = db.query(
                InferenceTask.model_id,
                func.count(InferenceTask.id).label('task_count')
            ).filter(
                InferenceTask.created_at >= one_day_ago
            ).group_by(
                InferenceTask.model_id
            ).all()
            
            for model_id, task_count in model_stats:
                # 检查是否有异常高的使用频率（例如：每小时超过100次）
                if task_count > 2400:  # 24小时 * 100次/小时
                    # 获取模型信息
                    from models.model import Model
                    model = db.query(Model).filter(Model.id == model_id).first()
                    if model:
                        # 检查是否已有告警
                        existing_alert = db.query(Alert).filter(
                            Alert.title.like(f"%模型 {model.name} %"),
                            Alert.status == AlertStatus.ACTIVE
                        ).first()
                        
                        if not existing_alert:
                            alert = Alert(
                                title=f"[系统] 模型 {model.name} 使用频率异常",
                                message=f"模型 {model.name} 在过去24小时内被使用 {task_count} 次，可能存在滥用。",
                                level=AlertLevel.MEDIUM,
                                status=AlertStatus.ACTIVE,
                                source_data={
                                    "model_id": model_id,
                                    "model_name": model.name,
                                    "task_count": task_count,
                                    "period_hours": 24
                                },
                                created_at=datetime.utcnow()
                            )
                            
                            db.add(alert)
                            db.commit()
                            logger.info(f"Created alert for abnormal model usage: {model.name}")
                            
        except Exception as e:
            logger.error(f"Error checking model usage: {str(e)}")
            db.rollback()
    
    def _get_system_metrics(self) -> Dict[str, float]:
        """获取系统资源指标（模拟）"""
        # 在实际项目中，应该使用psutil等库获取真实的系统资源使用情况
        import random
        
        # 模拟返回系统指标
        return {
            "cpu_usage": random.uniform(50, 95),  # 模拟CPU使用率
            "memory_usage": random.uniform(40, 90),  # 模拟内存使用率
            "disk_usage": random.uniform(30, 80),  # 模拟磁盘使用率
            "gpu_usage": random.uniform(20, 85),  # 模拟GPU使用率（如果有）
            "network_traffic": random.uniform(10, 1000),  # 模拟网络流量（MB/s）
            "timestamp": datetime.utcnow().isoformat()
        }
    
    def trigger_manual_alert(self, db: Session, title: str, message: str, 
                           level: AlertLevel, source_data: Optional[Dict[str, Any]] = None) -> Alert:
        """手动触发告警"""
        try:
            alert = Alert(
                title=title,
                message=message,
                level=level,
                status=AlertStatus.ACTIVE,
                source_data=source_data or {},
                created_at=datetime.utcnow()
            )
            
            db.add(alert)
            db.commit()
            db.refresh(alert)
            
            logger.info(f"Manual alert triggered: {title}")
            
            return alert
            
        except Exception as e:
            logger.error(f"Error triggering manual alert: {str(e)}")
            db.rollback()
            raise
    
    def get_active_alerts_summary(self, db: Session) -> Dict[str, Any]:
        """获取活跃告警摘要"""
        try:
            # 统计各级别的活跃告警数量
            from sqlalchemy import func
            
            level_counts = db.query(
                Alert.level,
                func.count(Alert.id).label('count')
            ).filter(
                Alert.status == AlertStatus.ACTIVE
            ).group_by(
                Alert.level
            ).all()
            
            # 获取最近的活跃告警
            recent_alerts = db.query(Alert).filter(
                Alert.status == AlertStatus.ACTIVE
            ).order_by(
                Alert.created_at.desc()
            ).limit(10).all()
            
            return {
                "total_active": sum(count for _, count in level_counts),
                "level_distribution": dict(level_counts),
                "recent_alerts": [{
                    "id": alert.id,
                    "title": alert.title,
                    "level": alert.level.value,
                    "created_at": alert.created_at.isoformat()
                } for alert in recent_alerts]
            }
            
        except Exception as e:
            logger.error(f"Error getting active alerts summary: {str(e)}")
            return {
                "error": str(e),
                "total_active": 0,
                "level_distribution": {},
                "recent_alerts": []
            }