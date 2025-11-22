"""任务模块初始化文件"""

# 推理任务模块
from .inference import (
    process_image_inference,
    process_video_inference,
    process_batch_inference,
    deploy_optimized_model,
    update_model_performance
)

# 监控任务模块
from .monitoring import (
    monitor_system_resources,
    check_model_health,
    monitor_stream_performance,
    collect_system_metrics,
    check_disk_space
)

# 清理任务模块
from .cleanup import (
    cleanup_expired_tasks,
    cleanup_old_results,
    cleanup_disk_space,
    optimize_database,
    verify_file_integrity
)

__all__ = [
    # 推理任务
    "process_image_inference",
    "process_video_inference",
    "process_batch_inference",
    "deploy_optimized_model",
    "update_model_performance",
    
    # 监控任务
    "monitor_system_resources",
    "check_model_health",
    "monitor_stream_performance",
    "collect_system_metrics",
    "check_disk_space",
    
    # 清理任务
    "cleanup_expired_tasks",
    "cleanup_old_results",
    "cleanup_disk_space",
    "optimize_database",
    "verify_file_integrity"
]