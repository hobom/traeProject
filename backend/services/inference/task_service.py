from sqlalchemy.orm import Session
from typing import Dict, Any, Optional, List
import logging
import asyncio
import json
from datetime import datetime
import uuid
import os

from models.inference import InferenceTask, InferenceResult, TaskStatus
from models.model import Model
from models.stream import Stream
from core.celery import app as celery_app
from core.config import settings

logger = logging.getLogger(__name__)


class TaskService:
    """推理任务服务类，负责任务的生命周期管理和性能监控"""
    
    def __init__(self):
        self.running_tasks: Dict[int, Dict] = {}
        self.task_performances: Dict[int, Dict] = {}
    
    async def start_task(self, db: Session, task: InferenceTask) -> bool:
        """启动推理任务"""
        try:
            # 检查任务状态
            if task.status != TaskStatus.CREATED and task.status != TaskStatus.STOPPED:
                logger.warning(f"Cannot start task {task.id}: invalid status {task.status}")
                return False
            
            # 验证模型和流
            model = db.query(Model).filter(Model.id == task.model_id).first()
            stream = db.query(Stream).filter(Stream.id == task.stream_id).first()
            
            if not model or not stream:
                logger.error(f"Cannot start task {task.id}: model or stream not found")
                return False
            
            # 更新任务状态
            task.status = TaskStatus.RUNNING
            task.started_at = datetime.utcnow()
            task.current_frame = 0
            task.last_frame_at = datetime.utcnow()
            task.fps = 0.0
            task.avg_inference_time_ms = 0.0
            
            db.commit()
            db.refresh(task)
            
            # 构建Celery任务参数
            celery_task_params = {
                'task_id': task.id,
                'model_path': model.path,
                'model_format': model.format,
                'stream_url': stream.url,
                'stream_type': stream.stream_type,
                'batch_size': task.batch_size,
                'inference_frequency': task.inference_frequency,
                'save_results': task.save_results,
                'mqtt_config': {
                    'enabled': task.push_to_mqtt,
                    'topic': task.mqtt_topic
                }
            }
            
            # 异步提交Celery任务
            # 注意：在实际项目中，这里应该使用异步的方式提交Celery任务
            # 但为了简化示例，这里使用同步方式
            task_id = self._submit_celery_task(celery_task_params)
            
            # 记录运行中的任务
            self.running_tasks[task.id] = {
                'celery_task_id': task_id,
                'started_at': datetime.utcnow()
            }
            
            logger.info(f"Task {task.id} started with Celery task ID: {task_id}")
            return True
            
        except Exception as e:
            logger.error(f"Error starting task {task.id}: {str(e)}")
            # 回滚状态变更
            db.rollback()
            return False
    
    async def pause_task(self, db: Session, task: InferenceTask) -> bool:
        """暂停推理任务"""
        try:
            if task.status != TaskStatus.RUNNING:
                logger.warning(f"Cannot pause task {task.id}: not running")
                return False
            
            # 更新任务状态
            task.status = TaskStatus.PAUSED
            db.commit()
            
            # 发送暂停信号到Celery任务（这里简化处理）
            if task.id in self.running_tasks:
                celery_task_id = self.running_tasks[task.id]['celery_task_id']
                # 实际项目中应该使用Celery的revoke或者自定义的信号机制
                logger.info(f"Pausing task {task.id} (Celery ID: {celery_task_id})")
            
            return True
            
        except Exception as e:
            logger.error(f"Error pausing task {task.id}: {str(e)}")
            db.rollback()
            return False
    
    async def resume_task(self, db: Session, task: InferenceTask) -> bool:
        """恢复暂停的推理任务"""
        try:
            if task.status != TaskStatus.PAUSED:
                logger.warning(f"Cannot resume task {task.id}: not paused")
                return False
            
            # 更新任务状态
            task.status = TaskStatus.RUNNING
            db.commit()
            
            # 发送恢复信号到Celery任务
            if task.id in self.running_tasks:
                celery_task_id = self.running_tasks[task.id]['celery_task_id']
                logger.info(f"Resuming task {task.id} (Celery ID: {celery_task_id})")
                # 实际项目中可能需要重新提交任务或发送恢复信号
            
            return True
            
        except Exception as e:
            logger.error(f"Error resuming task {task.id}: {str(e)}")
            db.rollback()
            return False
    
    async def stop_task(self, db: Session, task: InferenceTask) -> bool:
        """停止推理任务"""
        try:
            if task.status not in [TaskStatus.RUNNING, TaskStatus.PAUSED]:
                logger.warning(f"Cannot stop task {task.id}: invalid status {task.status}")
                return False
            
            # 发送停止信号到Celery任务
            if task.id in self.running_tasks:
                celery_task_id = self.running_tasks[task.id]['celery_task_id']
                # 实际项目中应该使用Celery的revoke方法
                celery_app.control.revoke(celery_task_id, terminate=True)
                logger.info(f"Stopping task {task.id} (Celery ID: {celery_task_id})")
                del self.running_tasks[task.id]
            
            # 更新任务状态
            task.status = TaskStatus.STOPPED
            task.stopped_at = datetime.utcnow()
            db.commit()
            
            return True
            
        except Exception as e:
            logger.error(f"Error stopping task {task.id}: {str(e)}")
            db.rollback()
            return False
    
    async def update_task_status(self, db: Session, task: InferenceTask, new_status: str) -> bool:
        """更新任务状态"""
        try:
            # 验证状态转换的合法性
            if not self._is_valid_status_transition(task.status, new_status):
                raise ValueError(f"Invalid status transition from {task.status} to {new_status}")
            
            task.status = new_status
            
            # 根据状态执行相应操作
            if new_status == TaskStatus.RUNNING and task.status != TaskStatus.RUNNING:
                task.started_at = datetime.utcnow()
            elif new_status == TaskStatus.STOPPED:
                task.stopped_at = datetime.utcnow()
            
            db.commit()
            return True
            
        except Exception as e:
            logger.error(f"Error updating task {task.id} status: {str(e)}")
            db.rollback()
            return False
    
    async def save_inference_result(self, db: Session, task_id: int, result_data: Dict[str, Any]) -> bool:
        """保存推理结果"""
        try:
            # 创建推理结果记录
            inference_result = InferenceResult(
                task_id=task_id,
                frame_number=result_data.get('frame_number', 0),
                timestamp=datetime.utcnow(),
                inference_time_ms=result_data.get('inference_time_ms', 0),
                results_json=json.dumps(result_data.get('results', {}))
            )
            
            db.add(inference_result)
            
            # 更新任务的统计信息
            task = db.query(InferenceTask).filter(InferenceTask.id == task_id).first()
            if task:
                task.current_frame = result_data.get('frame_number', task.current_frame or 0)
                task.last_frame_at = datetime.utcnow()
                
                # 更新FPS（简化计算，实际项目中应该更精确）
                if task.started_at:
                    elapsed = (task.last_frame_at - task.started_at).total_seconds()
                    if elapsed > 0:
                        task.fps = task.current_frame / elapsed
                
                # 更新平均推理时间
                if task.current_frame > 0:
                    current_sum = task.avg_inference_time_ms * (task.current_frame - 1)
                    new_time = result_data.get('inference_time_ms', 0)
                    task.avg_inference_time_ms = (current_sum + new_time) / task.current_frame
            
            db.commit()
            return True
            
        except Exception as e:
            logger.error(f"Error saving inference result for task {task_id}: {str(e)}")
            db.rollback()
            return False
    
    async def get_task_performance(self, task_id: int) -> Dict[str, Any]:
        """获取任务性能指标"""
        # 实际项目中，这里应该从监控系统或性能日志中获取数据
        # 这里返回模拟数据
        performance = {
            'task_id': task_id,
            'gpu_usage_percent': 65.5,
            'cpu_usage_percent': 30.2,
            'memory_usage_mb': 1536.0,
            'gpu_memory_usage_mb': 4096.0,
            'inference_times_ms': [15.2, 14.8, 15.5, 14.9, 15.1],
            'fps_history': [25.1, 25.3, 24.9, 25.0, 25.2],
            'dropped_frames': 5,
            'total_frames': 1000
        }
        
        # 记录性能数据用于后续分析
        self.task_performances[task_id] = performance
        
        return performance
    
    async def monitor_tasks(self, db: Session):
        """监控所有运行中的任务"""
        # 实际项目中，这应该是一个后台任务，定期检查任务状态
        # 例如：检查流是否在线，模型是否可用等
        try:
            running_tasks = db.query(InferenceTask).filter(
                InferenceTask.status.in_([TaskStatus.RUNNING, TaskStatus.PAUSED])
            ).all()
            
            for task in running_tasks:
                # 检查任务是否长时间没有更新
                if task.last_frame_at:
                    elapsed = (datetime.utcnow() - task.last_frame_at).total_seconds()
                    if elapsed > 60:  # 60秒没有更新
                        logger.warning(f"Task {task.id} hasn't processed frames for {elapsed} seconds")
                        # 可以考虑自动重启任务或发送告警
            
        except Exception as e:
            logger.error(f"Error monitoring tasks: {str(e)}")
    
    def _submit_celery_task(self, task_params: Dict[str, Any]) -> str:
        """提交Celery任务"""
        # 实际项目中，这里应该调用真实的Celery任务
        # 例如：celery_app.send_task('tasks.run_inference', kwargs=task_params)
        
        # 这里返回一个模拟的任务ID
        task_id = str(uuid.uuid4())
        
        # 记录任务提交日志
        logger.info(f"Submitted inference task with params: {task_params}")
        
        return task_id
    
    def _is_valid_status_transition(self, current_status: str, new_status: str) -> bool:
        """检查状态转换是否合法"""
        # 定义合法的状态转换
        transitions = {
            TaskStatus.CREATED: [TaskStatus.RUNNING, TaskStatus.STOPPED],
            TaskStatus.RUNNING: [TaskStatus.PAUSED, TaskStatus.STOPPED],
            TaskStatus.PAUSED: [TaskStatus.RUNNING, TaskStatus.STOPPED],
            TaskStatus.STOPPED: [TaskStatus.RUNNING]
        }
        
        return new_status in transitions.get(current_status, [])
    
    async def handle_task_failure(self, task_id: int, error_message: str, db: Session):
        """处理任务失败"""
        try:
            task = db.query(InferenceTask).filter(InferenceTask.id == task_id).first()
            if task:
                task.status = TaskStatus.ERROR
                task.error_message = error_message
                db.commit()
                
                # 从运行中的任务列表中移除
                if task_id in self.running_tasks:
                    del self.running_tasks[task_id]
                
                logger.error(f"Task {task_id} failed with error: {error_message}")
                
                # 实际项目中，这里应该发送告警通知
                # 例如：发送邮件、短信或企业微信通知
                
        except Exception as e:
            logger.error(f"Error handling task {task_id} failure: {str(e)}")
            db.rollback()