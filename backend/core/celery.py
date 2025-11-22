from celery import Celery
from config.config import settings
import os

# 创建Celery实例
celery_app = Celery(
    "cv_inference_platform",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND
)

# 配置Celery
celery_app.conf.update(
    task_serializer='json',
    accept_content=['json'],
    result_serializer='json',
    timezone='Asia/Shanghai',
    enable_utc=True,
    # 任务路由
    task_routes={
        'services.inference.tasks.*': {'queue': 'inference'},
        'services.stream.tasks.*': {'queue': 'stream'},
        'services.model.tasks.*': {'queue': 'model'},
    },
    # 任务超时设置
    task_time_limit=3600,
    task_soft_time_limit=3000,
)

# 自动发现任务
celery_app.autodiscover_tasks([
    'services.inference',
    'services.stream',
    'services.model',
])