"""Celery Beat 定时任务配置"""
from datetime import timedelta
from celery.schedules import crontab

# 定时任务配置
CELERY_BEAT_SCHEDULE = {
    # 系统监控任务
    "monitor-system-resources-every-5-minutes": {
        "task": "tasks.monitoring.monitor_system_resources",
        "schedule": timedelta(minutes=5),
        "args": (),
        "options": {
            "queue": "monitoring",
            "expires": 60 * 5,  # 5分钟后过期
        }
    },
    
    # 模型健康检查 - 每10分钟
    "check-model-health-every-10-minutes": {
        "task": "tasks.monitoring.check_model_health",
        "schedule": timedelta(minutes=10),
        "args": (),
        "options": {
            "queue": "monitoring",
            "expires": 60 * 10,
        }
    },
    
    # 流性能监控 - 每3分钟
    "monitor-stream-performance-every-3-minutes": {
        "task": "tasks.monitoring.monitor_stream_performance",
        "schedule": timedelta(minutes=3),
        "args": (),
        "options": {
            "queue": "monitoring",
            "expires": 60 * 3,
        }
    },
    
    # 磁盘空间检查 - 每小时
    "check-disk-space-every-hour": {
        "task": "tasks.monitoring.check_disk_space",
        "schedule": timedelta(hours=1),
        "args": (80,),  # 80% 阈值
        "options": {
            "queue": "monitoring",
            "expires": 60 * 60,
        }
    },
    
    # 清理过期任务 - 每天凌晨2点
    "cleanup-expired-tasks-daily": {
        "task": "tasks.cleanup.cleanup_expired_tasks",
        "schedule": crontab(hour=2, minute=0),
        "args": (7,),  # 保留7天
        "options": {
            "queue": "cleanup",
            "expires": 60 * 60 * 2,  # 2小时后过期
        }
    },
    
    # 清理旧结果数据 - 每周日凌晨3点
    "cleanup-old-results-weekly": {
        "task": "tasks.cleanup.cleanup_old_results",
        "schedule": crontab(hour=3, minute=0, day_of_week=0),
        "args": (30,),  # 保留30天
        "options": {
            "queue": "cleanup",
            "expires": 60 * 60 * 3,  # 3小时后过期
        }
    },
    
    # 磁盘空间清理 - 每天凌晨4点
    "cleanup-disk-space-daily": {
        "task": "tasks.cleanup.cleanup_disk_space",
        "schedule": crontab(hour=4, minute=0),
        "args": (85,),  # 85% 阈值
        "options": {
            "queue": "cleanup",
            "expires": 60 * 60 * 2,  # 2小时后过期
        }
    },
    
    # 数据库优化 - 每周六凌晨5点
    "optimize-database-weekly": {
        "task": "tasks.cleanup.optimize_database",
        "schedule": crontab(hour=5, minute=0, day_of_week=6),
        "args": (),
        "options": {
            "queue": "cleanup",
            "expires": 60 * 60 * 4,  # 4小时后过期
        }
    },
    
    # 文件完整性验证 - 每周一凌晨1点
    "verify-file-integrity-weekly": {
        "task": "tasks.cleanup.verify_file_integrity",
        "schedule": crontab(hour=1, minute=0, day_of_week=1),
        "args": (),
        "options": {
            "queue": "cleanup",
            "expires": 60 * 60 * 5,  # 5小时后过期
        }
    },
    
    # 模型性能更新 - 每小时
    "update-model-performance-every-hour": {
        "task": "tasks.inference.update_model_performance",
        "schedule": timedelta(hours=1),
        "args": (),
        "options": {
            "queue": "analytics",
            "expires": 60 * 60,
        }
    },
}

# 时区配置
CELERY_TIMEZONE = "Asia/Shanghai"
CELERY_ENABLE_UTC = True