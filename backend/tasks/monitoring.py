import os
import time
import logging
import psutil
import json
from typing import Dict, Any, List
from datetime import datetime, timedelta

from celery import shared_task
import redis
import socket
import GPUtil

from core.config import settings
from core.celery_config import update_task_progress
from models.model import Model, ModelVersion
from models.monitoring import (
    SystemMetrics, GPUUsage, ModelPerformance, 
    Alert, AlertSeverity, AlertStatus
)
from services.model.model_service import ModelService
from utils.model_utils import test_model_inference
from db.session import SessionLocal

logger = logging.getLogger(__name__)

# 初始化服务
model_service = ModelService()

# 系统资源阈值配置
SYSTEM_THRESHOLDS = {
    "cpu_usage": 90.0,  # CPU使用率阈值(%)
    "memory_usage": 90.0,  # 内存使用率阈值(%)
    "disk_usage": 90.0,  # 磁盘使用率阈值(%)
    "gpu_usage": 95.0,  # GPU使用率阈值(%)
    "gpu_memory_usage": 95.0,  # GPU内存使用率阈值(%)
    "temperature": 85.0,  # 温度阈值(°C)
    "response_time": 5.0,  # 响应时间阈值(秒)
}

def get_db():
    """获取数据库会话"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def get_system_metrics() -> Dict[str, Any]:
    """获取系统资源指标
    
    Returns:
        系统资源指标字典
    """
    # 获取CPU信息
    cpu_percent = psutil.cpu_percent(interval=0.1, percpu=True)
    avg_cpu_percent = psutil.cpu_percent(interval=0.1)
    
    # 获取内存信息
    memory = psutil.virtual_memory()
    
    # 获取磁盘信息
    disk = psutil.disk_usage('/')
    
    # 获取网络信息
    net_io = psutil.net_io_counters()
    
    # 获取进程信息
    process_count = len(psutil.pids())
    
    # 系统正常运行时间
    uptime = time.time() - psutil.boot_time()
    
    return {
        "hostname": socket.gethostname(),
        "timestamp": datetime.now().isoformat(),
        "cpu": {
            "percent": avg_cpu_percent,
            "per_core": cpu_percent,
            "count": psutil.cpu_count(logical=True),
            "physical_count": psutil.cpu_count(logical=False)
        },
        "memory": {
            "total": memory.total,
            "available": memory.available,
            "used": memory.used,
            "percent": memory.percent
        },
        "disk": {
            "total": disk.total,
            "used": disk.used,
            "free": disk.free,
            "percent": disk.percent
        },
        "network": {
            "bytes_sent": net_io.bytes_sent,
            "bytes_recv": net_io.bytes_recv,
            "packets_sent": net_io.packets_sent,
            "packets_recv": net_io.packets_recv
        },
        "process_count": process_count,
        "uptime_seconds": uptime
    }


def get_gpu_metrics() -> List[Dict[str, Any]]:
    """获取GPU使用情况
    
    Returns:
        GPU使用情况列表
    """
    gpu_metrics = []
    
    try:
        # 使用GPUtil获取GPU信息
        gpus = GPUtil.getGPUs()
        
        for gpu in gpus:
            gpu_metrics.append({
                "id": gpu.id,
                "name": gpu.name,
                "load_percent": gpu.load * 100,
                "memory_total": gpu.memoryTotal,
                "memory_used": gpu.memoryUsed,
                "memory_free": gpu.memoryFree,
                "memory_percent": gpu.memoryUtil * 100,
                "temperature": gpu.temperature,
                "uuid": gpu.uuid
            })
            
    except ImportError:
        logger.warning("GPUtil未安装，无法获取GPU信息")
    except Exception as e:
        logger.error(f"获取GPU信息失败: {str(e)}")
    
    return gpu_metrics


def check_redis_status() -> Dict[str, Any]:
    """检查Redis连接状态
    
    Returns:
        Redis状态信息
    """
    try:
        redis_client = redis.from_url(settings.redis_url)
        redis_info = redis_client.info()
        
        # 计算内存使用率
        memory_used = redis_info.get('used_memory', 0)
        memory_max = redis_info.get('maxmemory', float('inf'))
        memory_percent = (memory_used / memory_max * 100) if memory_max > 0 else 0
        
        return {
            "connected": True,
            "version": redis_info.get('redis_version', 'unknown'),
            "memory_used": memory_used,
            "memory_percent": memory_percent,
            "clients_connected": redis_info.get('connected_clients', 0),
            "keys_count": redis_info.get('db0', {}).get('keys', 0),
            "uptime": redis_info.get('uptime_in_seconds', 0)
        }
        
    except Exception as e:
        logger.error(f"Redis连接失败: {str(e)}")
        return {
            "connected": False,
            "error": str(e)
        }


def check_model_health(db, model_version: ModelVersion) -> Dict[str, Any]:
    """检查模型健康状态
    
    Args:
        db: 数据库会话
        model_version: 模型版本对象
        
    Returns:
        模型健康状态信息
    """
    health_info = {
        "model_id": model_version.model_id,
        "model_version_id": model_version.id,
        "model_name": model_version.name,
        "version": model_version.version,
        "timestamp": datetime.now().isoformat(),
        "status": "unknown"
    }
    
    try:
        # 检查模型文件是否存在
        model_path = model_version.get_model_path()
        if not os.path.exists(model_path):
            health_info["status"] = "error"
            health_info["error"] = "模型文件不存在"
            return health_info
        
        # 测试模型推理
        start_time = time.time()
        test_result = test_model_inference(model_path)
        inference_time = time.time() - start_time
        
        health_info["status"] = "healthy"
        health_info["inference_time_ms"] = inference_time * 1000
        health_info["test_result"] = test_result
        
        # 记录性能指标
        performance = ModelPerformance(
            model_version_id=model_version.id,
            inference_time_ms=inference_time * 1000,
            memory_usage=test_result.get("memory_used", 0),
            timestamp=datetime.now()
        )
        db.add(performance)
        db.commit()
        
    except Exception as e:
        logger.error(f"模型健康检查失败: {str(e)}")
        health_info["status"] = "error"
        health_info["error"] = str(e)
    
    return health_info


def create_alert(db, severity: AlertSeverity, message: str, details: Dict[str, Any] = None) -> Alert:
    """创建系统告警
    
    Args:
        db: 数据库会话
        severity: 告警级别
        message: 告警消息
        details: 详细信息
        
    Returns:
        告警对象
    """
    alert = Alert(
        severity=severity,
        message=message,
        details=json.dumps(details) if details else None,
        status=AlertStatus.ACTIVE,
        created_at=datetime.now()
    )
    
    db.add(alert)
    db.commit()
    db.refresh(alert)
    
    # 触发告警通知
    trigger_alert_notification(alert)
    
    return alert


def trigger_alert_notification(alert: Alert) -> None:
    """触发告警通知
    
    Args:
        alert: 告警对象
    """
    # 这里可以集成各种通知方式
    # 例如: 邮件、短信、Webhook、Slack等
    logger.warning(
        f"[告警] [{alert.severity.value}] {alert.message}\n详细信息: {alert.details}"
    )
    
    # TODO: 实现具体的通知逻辑
    # 例如: 发送邮件通知管理员
    # send_email_notification(alert)


def check_thresholds(metrics: Dict[str, Any], gpu_metrics: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """检查指标是否超过阈值
    
    Args:
        metrics: 系统指标
        gpu_metrics: GPU指标
        
    Returns:
        超过阈值的指标列表
    """
    threshold_breaches = []
    
    # 检查CPU使用率
    if metrics["cpu"]["percent"] > SYSTEM_THRESHOLDS["cpu_usage"]:
        threshold_breaches.append({
            "type": "cpu_usage",
            "current": metrics["cpu"]["percent"],
            "threshold": SYSTEM_THRESHOLDS["cpu_usage"],
            "message": f"CPU使用率过高: {metrics['cpu']['percent']}%"
        })
    
    # 检查内存使用率
    if metrics["memory"]["percent"] > SYSTEM_THRESHOLDS["memory_usage"]:
        threshold_breaches.append({
            "type": "memory_usage",
            "current": metrics["memory"]["percent"],
            "threshold": SYSTEM_THRESHOLDS["memory_usage"],
            "message": f"内存使用率过高: {metrics['memory']['percent']}%"
        })
    
    # 检查磁盘使用率
    if metrics["disk"]["percent"] > SYSTEM_THRESHOLDS["disk_usage"]:
        threshold_breaches.append({
            "type": "disk_usage",
            "current": metrics["disk"]["percent"],
            "threshold": SYSTEM_THRESHOLDS["disk_usage"],
            "message": f"磁盘使用率过高: {metrics['disk']['percent']}%"
        })
    
    # 检查GPU指标
    for gpu in gpu_metrics:
        # GPU使用率
        if gpu["load_percent"] > SYSTEM_THRESHOLDS["gpu_usage"]:
            threshold_breaches.append({
                "type": "gpu_usage",
                "gpu_id": gpu["id"],
                "gpu_name": gpu["name"],
                "current": gpu["load_percent"],
                "threshold": SYSTEM_THRESHOLDS["gpu_usage"],
                "message": f"GPU {gpu['id']} ({gpu['name']}) 使用率过高: {gpu['load_percent']}%"
            })
        
        # GPU内存使用率
        if gpu["memory_percent"] > SYSTEM_THRESHOLDS["gpu_memory_usage"]:
            threshold_breaches.append({
                "type": "gpu_memory_usage",
                "gpu_id": gpu["id"],
                "gpu_name": gpu["name"],
                "current": gpu["memory_percent"],
                "threshold": SYSTEM_THRESHOLDS["gpu_memory_usage"],
                "message": f"GPU {gpu['id']} ({gpu['name']}) 内存使用率过高: {gpu['memory_percent']}%"
            })
        
        # GPU温度
        if gpu["temperature"] > SYSTEM_THRESHOLDS["temperature"]:
            threshold_breaches.append({
                "type": "gpu_temperature",
                "gpu_id": gpu["id"],
                "gpu_name": gpu["name"],
                "current": gpu["temperature"],
                "threshold": SYSTEM_THRESHOLDS["temperature"],
                "message": f"GPU {gpu['id']} ({gpu['name']}) 温度过高: {gpu['temperature']}°C"
            })
    
    return threshold_breaches


@shared_task(bind=True)
def monitor_system_resources(self):
    """监控系统资源使用情况
    
    定期收集系统资源使用指标，并检查是否超过阈值
    """
    try:
        # 更新任务进度
        update_task_progress(self.request.id, 10, {"stage": "收集系统指标"})
        
        # 获取数据库会话
        db = next(get_db())
        
        # 收集系统指标
        system_metrics = get_system_metrics()
        update_task_progress(self.request.id, 30, {"stage": "收集GPU指标"})
        
        # 收集GPU指标
        gpu_metrics = get_gpu_metrics()
        update_task_progress(self.request.id, 50, {"stage": "检查Redis状态"})
        
        # 检查Redis状态
        redis_status = check_redis_status()
        
        # 保存系统指标到数据库
        system_metrics_entry = SystemMetrics(
            hostname=system_metrics["hostname"],
            cpu_usage=system_metrics["cpu"]["percent"],
            memory_usage=system_metrics["memory"]["percent"],
            memory_used=system_metrics["memory"]["used"],
            memory_total=system_metrics["memory"]["total"],
            disk_usage=system_metrics["disk"]["percent"],
            disk_used=system_metrics["disk"]["used"],
            disk_total=system_metrics["disk"]["total"],
            process_count=system_metrics["process_count"],
            network_bytes_sent=system_metrics["network"]["bytes_sent"],
            network_bytes_recv=system_metrics["network"]["bytes_recv"],
            timestamp=datetime.now()
        )
        db.add(system_metrics_entry)
        
        # 保存GPU指标到数据库
        for gpu in gpu_metrics:
            gpu_entry = GPUUsage(
                gpu_id=gpu["id"],
                gpu_name=gpu["name"],
                load_percent=gpu["load_percent"],
                memory_used=gpu["memory_used"],
                memory_total=gpu["memory_total"],
                memory_percent=gpu["memory_percent"],
                temperature=gpu["temperature"],
                timestamp=datetime.now()
            )
            db.add(gpu_entry)
        
        # 检查阈值
        update_task_progress(self.request.id, 70, {"stage": "检查阈值"})
        threshold_breaches = check_thresholds(system_metrics, gpu_metrics)
        
        # 处理阈值超界
        for breach in threshold_breaches:
            # 确定告警级别
            if breach["type"] in ["disk_usage", "gpu_temperature"]:
                severity = AlertSeverity.CRITICAL
            elif breach["type"] in ["cpu_usage", "memory_usage", "gpu_usage", "gpu_memory_usage"]:
                severity = AlertSeverity.WARNING
            else:
                severity = AlertSeverity.INFO
            
            # 创建告警
            create_alert(db, severity, breach["message"], breach)
        
        # 检查Redis连接
        if not redis_status["connected"]:
            create_alert(
                db,
                AlertSeverity.CRITICAL,
                "Redis连接失败",
                {"error": redis_status.get("error")}
            )
        
        db.commit()
        
        # 更新任务进度
        update_task_progress(self.request.id, 100, {"stage": "完成"})
        
        return {
            "status": "success",
            "timestamp": datetime.now().isoformat(),
            "threshold_breaches": threshold_breaches,
            "redis_connected": redis_status["connected"]
        }
        
    except Exception as e:
        logger.error(f"系统资源监控失败: {str(e)}")
        
        # 创建告警通知监控失败
        try:
            db = next(get_db())
            create_alert(
                db,
                AlertSeverity.ERROR,
                f"系统资源监控任务失败: {str(e)}",
                {"exception": str(e)}
            )
        except Exception:
            pass
        
        raise


@shared_task(bind=True)
def check_model_health(self):
    """检查所有模型的健康状态
    
    定期测试所有模型版本的推理功能
    """
    try:
        # 更新任务进度
        update_task_progress(self.request.id, 10, {"stage": "获取模型列表"})
        
        # 获取数据库会话
        db = next(get_db())
        
        # 获取所有活跃的模型版本
        active_model_versions = db.query(ModelVersion).filter(
            ModelVersion.is_active == True
        ).all()
        
        if not active_model_versions:
            return {
                "status": "success",
                "message": "没有活跃的模型版本",
                "timestamp": datetime.now().isoformat()
            }
        
        health_results = []
        unhealthy_models = []
        
        # 检查每个模型的健康状态
        for idx, model_version in enumerate(active_model_versions):
            health_info = check_model_health(db, model_version)
            health_results.append(health_info)
            
            # 检查是否健康
            if health_info["status"] != "healthy":
                unhealthy_models.append(health_info)
                
                # 创建告警
                create_alert(
                    db,
                    AlertSeverity.ERROR,
                    f"模型健康检查失败: {model_version.name} v{model_version.version}",
                    health_info
                )
            
            # 更新进度
            progress = 10 + ((idx + 1) / len(active_model_versions)) * 80
            update_task_progress(self.request.id, min(progress, 90), {
                "stage": "模型健康检查",
                "model": model_version.name,
                "progress": idx + 1,
                "total": len(active_model_versions)
            })
        
        # 清理过期的性能指标
        update_task_progress(self.request.id, 95, {"stage": "清理过期数据"})
        cleanup_old_performance_metrics(db)
        
        db.commit()
        
        # 更新任务进度
        update_task_progress(self.request.id, 100, {"stage": "完成"})
        
        return {
            "status": "success",
            "timestamp": datetime.now().isoformat(),
            "total_models": len(active_model_versions),
            "healthy_models": len(health_results) - len(unhealthy_models),
            "unhealthy_models": len(unhealthy_models),
            "unhealthy_details": unhealthy_models
        }
        
    except Exception as e:
        logger.error(f"模型健康检查失败: {str(e)}")
        
        # 创建告警通知监控失败
        try:
            db = next(get_db())
            create_alert(
                db,
                AlertSeverity.ERROR,
                f"模型健康检查任务失败: {str(e)}",
                {"exception": str(e)}
            )
        except Exception:
            pass
        
        raise


def cleanup_old_performance_metrics(db):
    """清理过期的性能指标数据
    
    Args:
        db: 数据库会话
    """
    try:
        # 删除30天前的性能指标
        cutoff_date = datetime.now() - timedelta(days=30)
        db.query(ModelPerformance).filter(
            ModelPerformance.timestamp < cutoff_date
        ).delete()
        
        # 删除30天前的系统指标
        db.query(SystemMetrics).filter(
            SystemMetrics.timestamp < cutoff_date
        ).delete()
        
        # 删除30天前的GPU使用记录
        db.query(GPUUsage).filter(
            GPUUsage.timestamp < cutoff_date
        ).delete()
        
    except Exception as e:
        logger.error(f"清理过期性能指标失败: {str(e)}")


@shared_task(bind=True)
def generate_performance_report(self, days: int = 7):
    """生成系统性能报告
    
    Args:
        days: 统计天数
        
    Returns:
        性能报告数据
    """
    try:
        # 更新任务进度
        update_task_progress(self.request.id, 10, {"stage": "生成报告"})
        
        # 获取数据库会话
        db = next(get_db())
        
        # 计算时间范围
        end_date = datetime.now()
        start_date = end_date - timedelta(days=days)
        
        # 获取系统指标统计
        update_task_progress(self.request.id, 30, {"stage": "获取系统指标"})
        system_metrics = db.query(SystemMetrics).filter(
            SystemMetrics.timestamp >= start_date,
            SystemMetrics.timestamp <= end_date
        ).order_by(SystemMetrics.timestamp).all()
        
        # 获取GPU使用统计
        update_task_progress(self.request.id, 50, {"stage": "获取GPU指标"})
        gpu_metrics = db.query(GPUUsage).filter(
            GPUUsage.timestamp >= start_date,
            GPUUsage.timestamp <= end_date
        ).order_by(GPUUsage.timestamp).all()
        
        # 获取模型性能统计
        update_task_progress(self.request.id, 70, {"stage": "获取模型性能"})
        model_performance = db.query(ModelPerformance).filter(
            ModelPerformance.timestamp >= start_date,
            ModelPerformance.timestamp <= end_date
        ).order_by(ModelPerformance.timestamp).all()
        
        # 生成报告
        report = {
            "period": {
                "start": start_date.isoformat(),
                "end": end_date.isoformat(),
                "days": days
            },
            "system_summary": generate_system_summary(system_metrics),
            "gpu_summary": generate_gpu_summary(gpu_metrics),
            "model_summary": generate_model_summary(model_performance, db),
            "generated_at": datetime.now().isoformat()
        }
        
        # 更新任务进度
        update_task_progress(self.request.id, 100, {"stage": "完成"})
        
        return report
        
    except Exception as e:
        logger.error(f"生成性能报告失败: {str(e)}")
        raise


def generate_system_summary(metrics: List[SystemMetrics]) -> Dict[str, Any]:
    """生成系统指标摘要
    
    Args:
        metrics: 系统指标列表
        
    Returns:
        系统摘要信息
    """
    if not metrics:
        return {
            "avg_cpu_usage": 0,
            "avg_memory_usage": 0,
            "avg_disk_usage": 0,
            "peak_cpu_usage": 0,
            "peak_memory_usage": 0,
            "peak_disk_usage": 0,
            "record_count": 0
        }
    
    # 计算平均值和峰值
    cpu_usages = [m.cpu_usage for m in metrics]
    memory_usages = [m.memory_usage for m in metrics]
    disk_usages = [m.disk_usage for m in metrics]
    
    return {
        "avg_cpu_usage": sum(cpu_usages) / len(cpu_usages),
        "avg_memory_usage": sum(memory_usages) / len(memory_usages),
        "avg_disk_usage": sum(disk_usages) / len(disk_usages),
        "peak_cpu_usage": max(cpu_usages),
        "peak_memory_usage": max(memory_usages),
        "peak_disk_usage": max(disk_usages),
        "record_count": len(metrics)
    }


def generate_gpu_summary(metrics: List[GPUUsage]) -> Dict[str, Any]:
    """生成GPU指标摘要
    
    Args:
        metrics: GPU指标列表
        
    Returns:
        GPU摘要信息
    """
    if not metrics:
        return {
            "gpus": [],
            "record_count": 0
        }
    
    # 按GPU分组
    gpu_groups = {}
    for metric in metrics:
        gpu_id = metric.gpu_id
        if gpu_id not in gpu_groups:
            gpu_groups[gpu_id] = {
                "name": metric.gpu_name,
                "usage_values": [],
                "memory_values": [],
                "temperature_values": []
            }
        
        gpu_groups[gpu_id]["usage_values"].append(metric.load_percent)
        gpu_groups[gpu_id]["memory_values"].append(metric.memory_percent)
        gpu_groups[gpu_id]["temperature_values"].append(metric.temperature)
    
    # 生成每个GPU的摘要
    gpu_summaries = []
    for gpu_id, data in gpu_groups.items():
        gpu_summaries.append({
            "id": gpu_id,
            "name": data["name"],
            "avg_usage": sum(data["usage_values"]) / len(data["usage_values"]),
            "avg_memory_usage": sum(data["memory_values"]) / len(data["memory_values"]),
            "avg_temperature": sum(data["temperature_values"]) / len(data["temperature_values"]),
            "peak_usage": max(data["usage_values"]),
            "peak_memory_usage": max(data["memory_values"]),
            "peak_temperature": max(data["temperature_values"])
        })
    
    return {
        "gpus": gpu_summaries,
        "record_count": len(metrics)
    }


def generate_model_summary(metrics: List[ModelPerformance], db) -> Dict[str, Any]:
    """生成模型性能摘要
    
    Args:
        metrics: 模型性能指标列表
        db: 数据库会话
        
    Returns:
        模型摘要信息
    """
    if not metrics:
        return {
            "models": [],
            "record_count": 0
        }
    
    # 按模型版本分组
    model_groups = {}
    for metric in metrics:
        model_version_id = metric.model_version_id
        if model_version_id not in model_groups:
            # 获取模型版本信息
            model_version = db.query(ModelVersion).filter(
                ModelVersion.id == model_version_id
            ).first()
            
            model_name = f"{model_version.name} v{model_version.version}" if model_version else f"Unknown {model_version_id}"
            
            model_groups[model_version_id] = {
                "name": model_name,
                "model_version_id": model_version_id,
                "inference_times": [],
                "memory_usages": []
            }
        
        model_groups[model_version_id]["inference_times"].append(metric.inference_time_ms)
        model_groups[model_version_id]["memory_usages"].append(metric.memory_usage)
    
    # 生成每个模型的摘要
    model_summaries = []
    for model_version_id, data in model_groups.items():
        model_summaries.append({
            "model_version_id": model_version_id,
            "name": data["name"],
            "avg_inference_time_ms": sum(data["inference_times"]) / len(data["inference_times"]),
            "p95_inference_time_ms": sorted(data["inference_times"])[int(len(data["inference_times"]) * 0.95)],
            "min_inference_time_ms": min(data["inference_times"]),
            "max_inference_time_ms": max(data["inference_times"]),
            "avg_memory_usage": sum(data["memory_usages"]) / len(data["memory_usages"]),
            "sample_count": len(data["inference_times"])
        })
    
    return {
        "models": model_summaries,
        "record_count": len(metrics)
    }