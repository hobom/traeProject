import os
import time
import logging
import json
from typing import Dict, Any, List
from datetime import datetime, timedelta
import shutil

from celery import shared_task
from sqlalchemy import and_

from core.config import settings
from core.celery_config import update_task_progress
from models.inference import InferenceTask, TaskStatus
from models.model import ModelVersion
from models.video import StreamInstance
from models.monitoring import SystemMetrics, GPUUsage, ModelPerformance, Alert
from db.session import SessionLocal
from utils.file_utils import ensure_directory, safe_delete

logger = logging.getLogger(__name__)

def get_db():
    """获取数据库会话"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def cleanup_expired_files(base_dir: str, max_age_days: int = 7) -> Dict[str, int]:
    """清理过期文件
    
    Args:
        base_dir: 基础目录路径
        max_age_days: 文件最大保留天数
        
    Returns:
        清理统计信息
    """
    if not os.path.exists(base_dir):
        logger.warning(f"目录不存在: {base_dir}")
        return {"deleted_files": 0, "deleted_bytes": 0, "errors": 0}
    
    now = time.time()
    cutoff_time = now - (max_age_days * 24 * 60 * 60)
    
    stats = {
        "deleted_files": 0,
        "deleted_bytes": 0,
        "errors": 0
    }
    
    try:
        for root, dirs, files in os.walk(base_dir):
            for file in files:
                file_path = os.path.join(root, file)
                
                try:
                    # 检查文件修改时间
                    if os.path.getmtime(file_path) < cutoff_time:
                        file_size = os.path.getsize(file_path)
                        safe_delete(file_path)
                        
                        stats["deleted_files"] += 1
                        stats["deleted_bytes"] += file_size
                        
                except Exception as e:
                    logger.error(f"删除文件失败 {file_path}: {str(e)}")
                    stats["errors"] += 1
            
            # 检查空目录
            for dir_name in dirs:
                dir_path = os.path.join(root, dir_name)
                
                try:
                    # 尝试删除空目录
                    if not os.listdir(dir_path):
                        os.rmdir(dir_path)
                except Exception:
                    pass
                    
    except Exception as e:
        logger.error(f"清理目录时发生错误 {base_dir}: {str(e)}")
    
    return stats


def cleanup_unused_model_files(db) -> Dict[str, int]:
    """清理未使用的模型文件
    
    Args:
        db: 数据库会话
        
    Returns:
        清理统计信息
    """
    stats = {
        "deleted_models": 0,
        "deleted_bytes": 0,
        "errors": 0
    }
    
    # 获取所有已删除的模型版本
    deleted_versions = db.query(ModelVersion).filter(
        ModelVersion.is_deleted == True
    ).all()
    
    # 检查保留时间
    retention_period = timedelta(days=settings.model_retention_days)
    now = datetime.now()
    
    for version in deleted_versions:
        # 检查是否超过保留期
        if version.deleted_at and (now - version.deleted_at) > retention_period:
            try:
                # 获取模型文件路径
                model_path = version.get_model_path()
                
                # 删除模型文件
                if os.path.exists(model_path):
                    file_size = os.path.getsize(model_path)
                    safe_delete(model_path)
                    
                    # 删除版本记录
                    db.delete(version)
                    
                    stats["deleted_models"] += 1
                    stats["deleted_bytes"] += file_size
                    
                    logger.info(f"已删除过期模型文件: {model_path}")
                    
            except Exception as e:
                logger.error(f"删除模型文件失败 {version.id}: {str(e)}")
                stats["errors"] += 1
    
    db.commit()
    return stats


def cleanup_abandoned_stream_files() -> Dict[str, int]:
    """清理废弃的流媒体文件
    
    Returns:
        清理统计信息
    """
    stats = {
        "deleted_files": 0,
        "deleted_bytes": 0,
        "errors": 0
    }
    
    # 检查HLS流目录
    hls_dir = settings.hls_stream_directory
    if os.path.exists(hls_dir):
        # 查找超过24小时未修改的目录
        hls_stats = cleanup_expired_files(hls_dir, 1)
        stats["deleted_files"] += hls_stats["deleted_files"]
        stats["deleted_bytes"] += hls_stats["deleted_bytes"]
        stats["errors"] += hls_stats["errors"]
    
    # 检查快照目录
    snapshot_dir = settings.stream_snapshot_directory
    if os.path.exists(snapshot_dir):
        # 查找超过7天未修改的快照
        snapshot_stats = cleanup_expired_files(snapshot_dir, 7)
        stats["deleted_files"] += snapshot_stats["deleted_files"]
        stats["deleted_bytes"] += snapshot_stats["deleted_bytes"]
        stats["errors"] += snapshot_stats["errors"]
    
    return stats


@shared_task(bind=True)
def cleanup_expired_tasks(self, days: int = 7):
    """清理过期的推理任务
    
    Args:
        days: 任务保留天数
        
    Returns:
        清理结果
    """
    try:
        # 更新任务进度
        update_task_progress(self.request.id, 10, {"stage": "初始化"})
        
        # 获取数据库会话
        db = next(get_db())
        
        # 计算截止日期
        cutoff_date = datetime.now() - timedelta(days=days)
        update_task_progress(self.request.id, 20, {"stage": "获取过期任务"})
        
        # 获取过期任务
        expired_tasks = db.query(InferenceTask).filter(
            InferenceTask.completed_at < cutoff_date,
            InferenceTask.status.in_([
                TaskStatus.COMPLETED,
                TaskStatus.FAILED,
                TaskStatus.CANCELLED
            ])
        ).all()
        
        total_tasks = len(expired_tasks)
        deleted_tasks = 0
        
        # 批量删除任务
        if total_tasks > 0:
            batch_size = 100
            
            for i in range(0, total_tasks, batch_size):
                batch = expired_tasks[i:i + batch_size]
                
                # 删除任务记录
                for task in batch:
                    db.delete(task)
                
                deleted_tasks += len(batch)
                db.commit()
                
                # 更新进度
                progress = 20 + (deleted_tasks / total_tasks) * 60
                update_task_progress(self.request.id, min(progress, 80), {
                    "stage": "删除过期任务",
                    "deleted": deleted_tasks,
                    "total": total_tasks
                })
        
        # 清理过期文件
        update_task_progress(self.request.id, 80, {"stage": "清理过期文件"})
        
        # 清理临时文件
        temp_dir = settings.temp_directory
        temp_stats = cleanup_expired_files(temp_dir, days)
        
        # 清理上传文件
        upload_dir = settings.upload_directory
        upload_stats = cleanup_expired_files(upload_dir, days)
        
        # 更新任务进度
        update_task_progress(self.request.id, 90, {"stage": "清理废弃模型"})
        
        # 清理未使用的模型文件
        model_stats = cleanup_unused_model_files(db)
        
        # 清理流媒体文件
        update_task_progress(self.request.id, 95, {"stage": "清理流媒体文件"})
        stream_stats = cleanup_abandoned_stream_files()
        
        # 更新任务进度
        update_task_progress(self.request.id, 100, {"stage": "完成"})
        
        return {
            "status": "success",
            "deleted_tasks": deleted_tasks,
            "temp_files": temp_stats,
            "upload_files": upload_stats,
            "model_files": model_stats,
            "stream_files": stream_stats,
            "timestamp": datetime.now().isoformat()
        }
        
    except Exception as e:
        logger.error(f"清理过期任务失败: {str(e)}")
        raise


@shared_task(bind=True)
def cleanup_old_results(self, days: int = 14):
    """清理旧的推理结果和监控数据
    
    Args:
        days: 数据保留天数
        
    Returns:
        清理结果
    """
    try:
        # 更新任务进度
        update_task_progress(self.request.id, 10, {"stage": "初始化"})
        
        # 获取数据库会话
        db = next(get_db())
        
        # 计算截止日期
        cutoff_date = datetime.now() - timedelta(days=days)
        
        # 清理系统指标
        update_task_progress(self.request.id, 20, {"stage": "清理系统指标"})
        system_metrics_deleted = db.query(SystemMetrics).filter(
            SystemMetrics.timestamp < cutoff_date
        ).delete()
        
        # 清理GPU使用记录
        update_task_progress(self.request.id, 40, {"stage": "清理GPU指标"})
        gpu_usage_deleted = db.query(GPUUsage).filter(
            GPUUsage.timestamp < cutoff_date
        ).delete()
        
        # 清理模型性能记录
        update_task_progress(self.request.id, 60, {"stage": "清理模型性能"})
        model_performance_deleted = db.query(ModelPerformance).filter(
            ModelPerformance.timestamp < cutoff_date
        ).delete()
        
        # 清理已解决的告警
        update_task_progress(self.request.id, 80, {"stage": "清理告警"})
        alert_deleted = db.query(Alert).filter(
            and_(
                Alert.created_at < cutoff_date,
                Alert.status == "resolved"
            )
        ).delete()
        
        # 提交更改
        db.commit()
        
        # 更新任务进度
        update_task_progress(self.request.id, 100, {"stage": "完成"})
        
        return {
            "status": "success",
            "system_metrics_deleted": system_metrics_deleted,
            "gpu_usage_deleted": gpu_usage_deleted,
            "model_performance_deleted": model_performance_deleted,
            "alerts_deleted": alert_deleted,
            "retention_days": days,
            "timestamp": datetime.now().isoformat()
        }
        
    except Exception as e:
        logger.error(f"清理旧结果失败: {str(e)}")
        raise


@shared_task(bind=True)
def cleanup_disk_space(self, threshold_percent: float = 85):
    """清理磁盘空间
    
    当磁盘使用率超过阈值时，执行清理操作
    
    Args:
        threshold_percent: 触发清理的磁盘使用率阈值
        
    Returns:
        清理结果
    """
    import psutil
    
    try:
        # 更新任务进度
        update_task_progress(self.request.id, 10, {"stage": "检查磁盘空间"})
        
        # 获取磁盘使用率
        disk_usage = psutil.disk_usage('/')
        current_percent = disk_usage.percent
        
        # 如果未超过阈值，直接返回
        if current_percent < threshold_percent:
            return {
                "status": "skipped",
                "reason": "磁盘使用率未超过阈值",
                "current_usage_percent": current_percent,
                "threshold_percent": threshold_percent,
                "timestamp": datetime.now().isoformat()
            }
        
        logger.warning(
            f"磁盘使用率 ({current_percent}%) 超过阈值 ({threshold_percent}%)，执行清理"
        )
        
        # 执行清理操作
        cleanup_results = {
            "temp_files": {"deleted_files": 0, "deleted_bytes": 0},
            "log_files": {"deleted_files": 0, "deleted_bytes": 0},
            "old_uploads": {"deleted_files": 0, "deleted_bytes": 0}
        }
        
        # 清理临时文件 (保留1天)
        update_task_progress(self.request.id, 30, {"stage": "清理临时文件"})
        temp_dir = settings.temp_directory
        if os.path.exists(temp_dir):
            cleanup_results["temp_files"] = cleanup_expired_files(temp_dir, 1)
        
        # 清理日志文件 (保留7天)
        update_task_progress(self.request.id, 50, {"stage": "清理日志文件"})
        log_dir = settings.log_directory
        if os.path.exists(log_dir):
            cleanup_results["log_files"] = cleanup_expired_files(log_dir, 7)
        
        # 清理旧的上传文件 (保留3天)
        update_task_progress(self.request.id, 70, {"stage": "清理上传文件"})
        upload_dir = settings.upload_directory
        if os.path.exists(upload_dir):
            cleanup_results["old_uploads"] = cleanup_expired_files(upload_dir, 3)
        
        # 清理废弃的流媒体文件
        update_task_progress(self.request.id, 85, {"stage": "清理流媒体文件"})
        cleanup_results["stream_files"] = cleanup_abandoned_stream_files()
        
        # 重新检查磁盘使用率
        update_task_progress(self.request.id, 95, {"stage": "检查清理后磁盘空间"})
        new_disk_usage = psutil.disk_usage('/')
        new_percent = new_disk_usage.percent
        freed_bytes = disk_usage.used - new_disk_usage.used
        
        # 更新任务进度
        update_task_progress(self.request.id, 100, {"stage": "完成"})
        
        return {
            "status": "success",
            "before_cleanup": {
                "usage_percent": current_percent,
                "used_bytes": disk_usage.used,
                "free_bytes": disk_usage.free
            },
            "after_cleanup": {
                "usage_percent": new_percent,
                "used_bytes": new_disk_usage.used,
                "free_bytes": new_disk_usage.free
            },
            "freed_bytes": freed_bytes,
            "cleanup_results": cleanup_results,
            "threshold_percent": threshold_percent,
            "timestamp": datetime.now().isoformat()
        }
        
    except Exception as e:
        logger.error(f"清理磁盘空间失败: {str(e)}")
        raise


@shared_task(bind=True)
def optimize_database(self):
    """优化数据库
    
    执行数据库优化操作，如VACUUM、分析等
    """
    try:
        # 更新任务进度
        update_task_progress(self.request.id, 10, {"stage": "初始化"})
        
        # 获取数据库会话
        db = next(get_db())
        
        # 根据数据库类型执行不同的优化操作
        from sqlalchemy import text
        
        # PostgreSQL优化
        update_task_progress(self.request.id, 30, {"stage": "执行数据库优化"})
        
        try:
            # 执行VACUUM
            db.execute(text("VACUUM"))
            logger.info("执行VACUUM成功")
            
            # 执行ANALYZE
            db.execute(text("ANALYZE"))
            logger.info("执行ANALYZE成功")
            
            # 对于大表执行VACUUM FULL（谨慎使用）
            # 这里可以添加特定表的优化
            
        except Exception as db_error:
            logger.warning(f"数据库优化操作失败: {str(db_error)}")
            # 继续执行，不中断整个任务
        
        # 更新任务进度
        update_task_progress(self.request.id, 70, {"stage": "重建索引"})
        
        try:
            # 重建索引（可选，根据需要）
            # 这里可以根据实际情况添加索引重建逻辑
            pass
            
        except Exception as idx_error:
            logger.warning(f"索引重建失败: {str(idx_error)}")
        
        # 更新任务进度
        update_task_progress(self.request.id, 100, {"stage": "完成"})
        
        return {
            "status": "success",
            "timestamp": datetime.now().isoformat(),
            "message": "数据库优化操作已执行"
        }
        
    except Exception as e:
        logger.error(f"数据库优化任务失败: {str(e)}")
        raise


@shared_task(bind=True)
def verify_file_integrity(self):
    """验证文件完整性
    
    检查所有存储的模型文件和重要文件的完整性
    """
    try:
        # 更新任务进度
        update_task_progress(self.request.id, 10, {"stage": "初始化"})
        
        # 获取数据库会话
        db = next(get_db())
        
        # 检查所有活跃模型版本的文件完整性
        update_task_progress(self.request.id, 20, {"stage": "获取模型列表"})
        model_versions = db.query(ModelVersion).filter(
            ModelVersion.is_active == True,
            ModelVersion.is_deleted == False
        ).all()
        
        results = {
            "total": len(model_versions),
            "valid": 0,
            "invalid": 0,
            "missing": 0,
            "errors": []
        }
        
        for idx, version in enumerate(model_versions):
            try:
                # 检查模型文件是否存在
                model_path = version.get_model_path()
                
                if not os.path.exists(model_path):
                    results["missing"] += 1
                    results["errors"].append({
                        "model_version_id": version.id,
                        "model_name": version.name,
                        "error": "文件不存在",
                        "path": model_path
                    })
                    logger.warning(f"模型文件缺失: {model_path}")
                    continue
                
                # 验证文件大小
                actual_size = os.path.getsize(model_path)
                if version.file_size and actual_size != version.file_size:
                    results["invalid"] += 1
                    results["errors"].append({
                        "model_version_id": version.id,
                        "model_name": version.name,
                        "error": "文件大小不匹配",
                        "expected": version.file_size,
                        "actual": actual_size
                    })
                    logger.warning(
                        f"模型文件大小不匹配: {version.name} v{version.version}"
                    )
                    continue
                
                # 验证文件校验和
                if version.checksum:
                    from hashlib import sha256
                    
                    try:
                        with open(model_path, 'rb') as f:
                            file_hash = sha256()
                            while chunk := f.read(8192):
                                file_hash.update(chunk)
                        
                        computed_checksum = file_hash.hexdigest()
                        
                        if computed_checksum != version.checksum:
                            results["invalid"] += 1
                            results["errors"].append({
                                "model_version_id": version.id,
                                "model_name": version.name,
                                "error": "校验和不匹配",
                                "path": model_path
                            })
                            logger.warning(
                                f"模型文件校验和不匹配: {version.name} v{version.version}"
                            )
                            continue
                    
                    except Exception as hash_error:
                        results["errors"].append({
                            "model_version_id": version.id,
                            "model_name": version.name,
                            "error": f"计算校验和失败: {str(hash_error)}"
                        })
                        continue
                
                # 文件验证通过
                results["valid"] += 1
                
            except Exception as e:
                results["errors"].append({
                    "model_version_id": version.id,
                    "model_name": version.name,
                    "error": f"验证失败: {str(e)}"
                })
            
            # 更新进度
            progress = 20 + ((idx + 1) / len(model_versions)) * 70
            update_task_progress(self.request.id, min(progress, 90), {
                "stage": "验证文件完整性",
                "verified": idx + 1,
                "total": len(model_versions)
            })
        
        # 更新任务进度
        update_task_progress(self.request.id, 100, {"stage": "完成"})
        
        # 如果有错误，创建告警
        if results["invalid"] > 0 or results["missing"] > 0:
            try:
                from models.monitoring import Alert, AlertSeverity, AlertStatus
                
                alert = Alert(
                    severity=AlertSeverity.ERROR,
                    message=f"文件完整性验证失败: {results['invalid']}个无效文件，{results['missing']}个缺失文件",
                    details=json.dumps(results),
                    status=AlertStatus.ACTIVE,
                    created_at=datetime.now()
                )
                db.add(alert)
                db.commit()
            except Exception as alert_error:
                logger.error(f"创建告警失败: {str(alert_error)}")
        
        return {
            "status": "success",
            "results": results,
            "timestamp": datetime.now().isoformat()
        }
        
    except Exception as e:
        logger.error(f"文件完整性验证失败: {str(e)}")
        raise