import os
import json
import logging
from typing import Dict, Any, List, Optional
from datetime import timedelta

from celery import Celery, Task
from celery.schedules import crontab
from celery.result import AsyncResult
from celery.signals import task_failure, task_success, task_retry
import redis

from core.config import settings

logger = logging.getLogger(__name__)

# 创建Celery实例
celery_app = Celery(
    "vision_inference",
    broker=settings.redis_url,
    backend=settings.redis_url,
    include=[
        "tasks.inference",
        "tasks.monitoring",
        "tasks.cleanup",
        "tasks.model_update"
    ]
)

# 配置Celery
celery_app.conf.update(
    # 基本配置
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone=settings.timezone,
    enable_utc=True,
    
    # 任务队列配置
    task_default_queue="default",
    task_queues={
        "default": {
            "exchange": "default",
            "routing_key": "default",
        },
        "inference": {
            "exchange": "inference",
            "routing_key": "inference.tasks",
            "queue_arguments": {
                "x-max-priority": 10  # 支持优先级
            }
        },
        "monitoring": {
            "exchange": "monitoring",
            "routing_key": "monitoring.tasks",
        },
        "cleanup": {
            "exchange": "cleanup",
            "routing_key": "cleanup.tasks",
        },
        "model_update": {
            "exchange": "model_update",
            "routing_key": "model_update.tasks",
        }
    },
    
    # 任务路由配置
    task_routes={
        "tasks.inference.*": {"queue": "inference"},
        "tasks.monitoring.*": {"queue": "monitoring"},
        "tasks.cleanup.*": {"queue": "cleanup"},
        "tasks.model_update.*": {"queue": "model_update"},
    },
    
    # 任务超时配置
    task_time_limit=3600,  # 1小时超时
    task_soft_time_limit=3000,  # 50分钟软超时
    
    # 重试配置
    task_retry_backoff=True,
    task_retry_backoff_max=3600,  # 最大重试间隔1小时
    task_retry_for=[Exception],  # 对所有异常进行重试
    task_acks_late=True,  # 任务完成后再确认
    task_track_started=True,  # 跟踪任务启动状态
    
    # 结果配置
    result_expires=timedelta(days=7),  # 结果保存7天
    
    # 并发配置
    worker_concurrency=settings.celery_worker_concurrency,
    worker_prefetch_multiplier=1,  # 每次只获取一个任务
    
    # 心跳配置
    broker_heartbeat=10,
    
    # 安全配置
    broker_use_ssl=settings.redis_use_ssl,
    redis_backend_use_ssl=settings.redis_use_ssl,
)

# 加载详细的定时任务配置
try:
    from .beat_config import CELERY_BEAT_SCHEDULE, CELERY_TIMEZONE, CELERY_ENABLE_UTC
    celery_app.conf.beat_schedule = CELERY_BEAT_SCHEDULE
    celery_app.conf.timezone = CELERY_TIMEZONE or settings.timezone
    celery_app.conf.enable_utc = CELERY_ENABLE_UTC
    logger.info("成功加载详细的定时任务配置")
except ImportError:
    # 如果beat_config不存在，使用默认配置
    celery_app.conf.beat_schedule = {
        "cleanup-expired-tasks": {
            "task": "tasks.cleanup.cleanup_expired_tasks",
            "schedule": crontab(minute=0, hour=2),  # 每天凌晨2点执行
            "args": (7,),  # 保留7天
        },
        "cleanup-old-results": {
            "task": "tasks.cleanup.cleanup_old_results",
            "schedule": crontab(minute=30, hour=2),  # 每天凌晨2:30执行
            "args": (30,),  # 保留30天
        },
        "monitor-system-resources": {
            "task": "tasks.monitoring.monitor_system_resources",
            "schedule": timedelta(minutes=5),  # 每5分钟执行一次
            "args": (),
        },
        "check-model-health": {
            "task": "tasks.monitoring.check_model_health",
            "schedule": timedelta(minutes=10),  # 每10分钟执行一次
            "args": (),
        },
    }
    logger.warning("使用默认定时任务配置")


# 初始化钩子
def init_celery():
    """初始化Celery应用"""
    try:
        # 测试连接
        from celery.result import AsyncResult
        test_task = celery_app.send_task("tasks.inference.test_task")
        logger.info(f"Celery初始化成功，测试任务ID: {test_task.id}")
        
    except Exception as e:
        logger.error(f"Celery初始化失败: {str(e)}")
        raise RuntimeError(f"Celery初始化失败: {str(e)}")


# 任务状态管理
def get_task_status(task_id: str) -> Dict[str, Any]:
    """获取任务状态
    
    Args:
        task_id: 任务ID
        
    Returns:
        包含任务状态信息的字典
    """
    from celery.result import AsyncResult
    
    result = AsyncResult(task_id, app=celery_app)
    
    status_info = {
        "task_id": task_id,
        "status": result.status,
        "successful": result.successful(),
        "failed": result.failed(),
        "ready": result.ready(),
        "traceback": result.traceback if result.failed() else None,
        "result": result.result if result.ready() else None,
        "date_done": result.date_done if result.ready() else None,
        "children": [child.id for child in result.children] if result.children else [],
    }
    
    return status_info


def cancel_task(task_id: str) -> bool:
    """取消任务
    
    Args:
        task_id: 任务ID
        
    Returns:
        是否取消成功
    """
    try:
        from celery.result import AsyncResult
        result = AsyncResult(task_id, app=celery_app)
        
        # 只有在任务准备好之前才能取消
        if not result.ready():
            return celery_app.control.revoke(task_id, terminate=True, signal='SIGKILL')
        
        return False
    except Exception as e:
        logger.error(f"取消任务失败: {str(e)}")
        return False


def retry_task(task_id: str) -> str:
    """重试失败的任务
    
    Args:
        task_id: 任务ID
        
    Returns:
        新任务ID
    """
    from celery.result import AsyncResult
    
    try:
        result = AsyncResult(task_id, app=celery_app)
        
        # 只有失败的任务才能重试
        if result.failed():
            # 获取原始任务的信息
            task_name = result.task_name
            args = result.args
            kwargs = result.kwargs or {}
            
            # 提交新任务
            new_task = celery_app.send_task(task_name, args=args, kwargs=kwargs)
            logger.info(f"任务重试成功: {task_id} -> {new_task.id}")
            
            return new_task.id
        
        raise ValueError("只有失败的任务才能重试")
        
    except Exception as e:
        logger.error(f"重试任务失败: {str(e)}")
        raise RuntimeError(f"重试任务失败: {str(e)}")


def get_active_tasks(worker_name: str = None) -> List[Dict[str, Any]]:
    """获取活跃任务列表
    
    Args:
        worker_name: 可选的worker名称过滤
        
    Returns:
        活跃任务列表
    """
    try:
        inspect = celery_app.control.inspect()
        
        if worker_name:
            active_tasks = inspect.active([worker_name])
        else:
            active_tasks = inspect.active()
        
        if not active_tasks:
            return []
        
        # 格式化任务信息
        all_tasks = []
        for worker, tasks in active_tasks.items():
            for task in tasks:
                task_info = {
                    "worker": worker,
                    "task_id": task.get("id"),
                    "name": task.get("name"),
                    "args": task.get("args"),
                    "kwargs": task.get("kwargs"),
                    "time_start": task.get("time_start"),
                    "runtime": task.get("runtime"),
                    "delivery_info": task.get("delivery_info"),
                }
                all_tasks.append(task_info)
        
        return all_tasks
        
    except Exception as e:
        logger.error(f"获取活跃任务失败: {str(e)}")
        raise RuntimeError(f"获取活跃任务失败: {str(e)}")


def get_worker_stats() -> Dict[str, Any]:
    """获取Worker统计信息
    
    Returns:
        Worker统计信息字典
    """
    try:
        inspect = celery_app.control.inspect()
        
        stats = {
            "active_workers": [],
            "stats": inspect.stats() or {},
            "active_tasks": inspect.active() or {},
            "registered_tasks": inspect.registered() or {},
            "scheduled_tasks": inspect.scheduled() or {},
            "reserved_tasks": inspect.reserved() or {},
        }
        
        # 获取活跃的worker名称
        stats["active_workers"] = list(stats["stats"].keys())
        
        return stats
        
    except Exception as e:
        logger.error(f"获取Worker统计信息失败: {str(e)}")
        raise RuntimeError(f"获取Worker统计信息失败: {str(e)}")


def broadcast_command(command: str, **kwargs) -> Dict[str, Any]:
    """向所有Worker广播命令
    
    Args:
        command: 命令名称
        **kwargs: 命令参数
        
    Returns:
        执行结果
    """
    try:
        result = celery_app.control.broadcast(command, **kwargs)
        logger.info(f"广播命令: {command}, 结果: {result}")
        return {"success": True, "result": result}
        
    except Exception as e:
        logger.error(f"广播命令失败: {str(e)}")
        raise RuntimeError(f"广播命令失败: {str(e)}")


# 任务优先级配置
class TaskPriority:
    """任务优先级常量"""
    CRITICAL = 10
    HIGH = 8
    MEDIUM = 5
    LOW = 3
    LOWEST = 1


# 任务状态常量
class TaskStatus:
    """任务状态常量"""
    PENDING = "PENDING"
    STARTED = "STARTED"
    RETRY = "RETRY"
    FAILURE = "FAILURE"
    SUCCESS = "SUCCESS"
    REVOKED = "REVOKED"


# 任务进度跟踪
# Redis连接管理
class RedisManager:
    """Redis连接管理类"""
    _redis_client = None
    
    @classmethod
    def get_redis_client(cls):
        """获取Redis客户端实例"""
        if cls._redis_client is None:
            try:
                cls._redis_client = redis.from_url(
                    settings.redis_url,
                    decode_responses=True,
                    socket_connect_timeout=5,
                    socket_timeout=30
                )
                # 测试连接
                cls._redis_client.ping()
                logger.info("Redis连接已建立")
            except Exception as e:
                logger.error(f"Redis连接失败: {str(e)}")
                cls._redis_client = None
        return cls._redis_client
    
    @classmethod
    def close_redis_client(cls):
        """关闭Redis连接"""
        if cls._redis_client is not None:
            try:
                cls._redis_client.close()
                logger.info("Redis连接已关闭")
            except Exception as e:
                logger.error(f"关闭Redis连接失败: {str(e)}")
            finally:
                cls._redis_client = None


def update_task_progress(task_id: str, progress: float, metadata: Dict[str, Any] = None) -> None:
    """更新任务进度
    
    Args:
        task_id: 任务ID
        progress: 进度百分比 (0-100)
        metadata: 附加元数据
    """
    try:
        # 确保进度在有效范围内
        progress = min(max(progress, 0), 100)
        
        progress_data = {
            "progress": progress,
            "updated_at": str(celery_app.now()),
            "metadata": metadata or {}
        }
        
        # 使用Redis存储任务进度
        redis_client = RedisManager.get_redis_client()
        if redis_client:
            progress_key = f"task_progress:{task_id}"
            
            # 保存到Redis，设置过期时间为1天
            redis_client.setex(
                progress_key,
                timedelta(days=1),
                json.dumps(progress_data)
            )
            logger.debug(f"任务 {task_id} 进度更新为 {progress}%")
        else:
            logger.warning("Redis不可用，任务进度无法保存")
            
    except Exception as e:
        logger.error(f"更新任务进度失败: {str(e)}")


def get_task_progress(task_id: str) -> Dict[str, Any]:
    """获取任务进度
    
    Args:
        task_id: 任务ID
        
    Returns:
        进度信息字典
    """
    try:
        redis_client = RedisManager.get_redis_client()
        if redis_client:
            progress_key = f"task_progress:{task_id}"
            
            progress_data = redis_client.get(progress_key)
            if progress_data:
                return json.loads(progress_data)
        
        return {"progress": 0, "metadata": {}}
        
    except Exception as e:
        logger.error(f"获取任务进度失败: {str(e)}")
        return {"progress": 0, "metadata": {}}


# 任务信号处理
@task_failure.connect
def handle_task_failure(sender, **kwargs):
    """处理任务失败信号"""
    task_id = kwargs.get('task_id')
    exception = kwargs.get('exception')
    
    logger.error(f"任务 {task_id} 失败: {str(exception)}")
    
    # 更新任务状态
    update_task_progress(
        task_id,
        100,
        {'status': 'failed', 'error': str(exception)}
    )

@task_success.connect
def handle_task_success(sender, **kwargs):
    """处理任务成功信号"""
    task_id = kwargs.get('task_id')
    result = kwargs.get('result')
    
    logger.info(f"任务 {task_id} 成功完成")
    
    # 更新任务状态
    update_task_progress(
        task_id,
        100,
        {'status': 'completed', 'result': result}
    )

@task_retry.connect
def handle_task_retry(sender, **kwargs):
    """处理任务重试信号"""
    task_id = kwargs.get('task_id')
    exception = kwargs.get('exception')
    retry_count = kwargs.get('retry_count')
    
    logger.warning(
        f"任务 {task_id} 正在重试 ({retry_count})，原因: {str(exception)}"
    )
    
    # 更新任务状态
    update_task_progress(
        task_id,
        50,  # 重试时设置为50%进度
        {'status': 'retrying', 'retry_count': retry_count, 'error': str(exception)}
    )


class DatabaseTask(Task):
    """带有数据库会话的基础任务类"""
    abstract = True
    
    def __init__(self):
        self._db = None
    
    @property
    def db(self):
        """获取数据库会话"""
        if self._db is None:
            from db.session import SessionLocal
            self._db = SessionLocal()
        return self._db
    
    def after_return(self, status, retval, task_id, args, kwargs, einfo):
        """任务完成后关闭数据库会话"""
        if self._db is not None:
            self._db.close()
            self._db = None


def get_full_task_info(task_id: str) -> Dict[str, Any]:
    """获取完整的任务信息，包括状态和进度
    
    Args:
        task_id: 任务ID
        
    Returns:
        包含完整任务信息的字典
    """
    # 获取任务状态
    status_info = get_task_status(task_id)
    
    # 获取任务进度
    progress_info = get_task_progress(task_id)
    
    # 合并信息
    full_info = {
        **status_info,
        "progress": progress_info.get("progress", 0),
        "progress_metadata": progress_info.get("metadata", {}),
        "progress_updated_at": progress_info.get("updated_at")
    }
    
    return full_info


def purge_queue(queue_name: str = "default") -> Dict[str, int]:
    """清空指定队列中的任务
    
    Args:
        queue_name: 队列名称
        
    Returns:
        包含清除任务数量的字典
    """
    try:
        # 获取队列中的任务数量
        from celery.bin.purge import purge
        result = celery_app.control.purge([queue_name])
        logger.info(f"已清空队列 {queue_name} 中的 {result} 个任务")
        return {"purged": result, "queue": queue_name}
    except Exception as e:
        logger.error(f"清空队列失败: {str(e)}")
        raise RuntimeError(f"清空队列失败: {str(e)}")