import os
import logging
import time
from typing import Dict, Any, List, Optional, Union
from datetime import datetime
import base64
import json

from celery import shared_task
from celery.result import AsyncResult
import numpy as np
import cv2
import onnxruntime as ort

from core.celery_config import update_task_progress, TaskPriority
from core.config import settings
from models.model import Model, ModelVersion
from models.inference import InferenceTask, TaskStatus as DBTaskStatus
from schemas.inference import InferenceResult
from services.model.model_service import ModelService
from services.model.optimization_service import ModelOptimizationService
from utils.model_utils import preprocess_image
from utils.ffmpeg_utils import FFmpegUtils
from db.session import SessionLocal

logger = logging.getLogger(__name__)

# 初始化ONNX Runtime会话缓存
ONNX_SESSIONS_CACHE = {}

# 初始化模型服务实例
model_service = ModelService()
optimization_service = ModelOptimizationService()
ffmpeg_utils = FFmpegUtils()

def get_db():
    """获取数据库会话"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def load_model_session(model_version: ModelVersion) -> ort.InferenceSession:
    """加载ONNX模型会话并缓存
    
    Args:
        model_version: 模型版本对象
        
    Returns:
        ONNX Runtime会话
    """
    cache_key = f"{model_version.id}_{model_version.checksum}"
    
    # 检查缓存中是否已有模型
    if cache_key in ONNX_SESSIONS_CACHE:
        logger.info(f"从缓存加载模型: {model_version.name} v{model_version.version}")
        return ONNX_SESSIONS_CACHE[cache_key]
    
    # 加载模型
    try:
        model_path = model_version.get_model_path()
        
        # 根据硬件配置选择执行提供程序
        providers = []
        if settings.use_cuda:
            providers.append(("CUDAExecutionProvider", {
                "device_id": 0,
                "cudnn_conv_algo_search": "EXHAUSTIVE",
                "arena_extend_strategy": "kNextPowerOfTwo"
            }))
        
        # 添加CPU作为后备
        providers.append(("CPUExecutionProvider", {
            "arena_extend_strategy": "kNextPowerOfTwo",
            "inter_op_num_threads": settings.cpu_threads,
            "intra_op_num_threads": settings.cpu_threads
        }))
        
        # 创建会话
        session = ort.InferenceSession(
            model_path,
            providers=providers,
            sess_options=ort.SessionOptions()
        )
        
        # 配置会话选项
        session.set_providers(providers)
        
        # 缓存模型会话
        ONNX_SESSIONS_CACHE[cache_key] = session
        logger.info(f"模型加载成功: {model_version.name} v{model_version.version}")
        
        return session
        
    except Exception as e:
        logger.error(f"模型加载失败: {str(e)}")
        raise RuntimeError(f"无法加载模型: {str(e)}")


def clear_model_cache(model_version_id: Optional[int] = None) -> None:
    """清除模型缓存
    
    Args:
        model_version_id: 可选的模型版本ID，如果不提供则清除所有缓存
    """
    global ONNX_SESSIONS_CACHE
    
    if model_version_id:
        # 清除特定模型的缓存
        cache_keys_to_remove = []
        for key in ONNX_SESSIONS_CACHE.keys():
            if key.startswith(f"{model_version_id}_"):
                cache_keys_to_remove.append(key)
        
        for key in cache_keys_to_remove:
            del ONNX_SESSIONS_CACHE[key]
        logger.info(f"已清除模型版本 {model_version_id} 的缓存")
    else:
        # 清除所有缓存
        ONNX_SESSIONS_CACHE.clear()
        logger.info("已清除所有模型缓存")


@shared_task(bind=True)
async def test_task(self):
    """测试任务"""
    logger.info("执行测试任务")
    update_task_progress(self.request.id, 100)
    return {"status": "success", "message": "测试任务执行成功"}


@shared_task(bind=True)
def process_image_inference(
    self,
    model_version_id: int,
    image_data: str,
    preprocess_config: Dict[str, Any],
    task_id: str = None
):
    """处理单张图像推理
    
    Args:
        model_version_id: 模型版本ID
        image_data: Base64编码的图像数据
        preprocess_config: 预处理配置
        task_id: 任务ID
        
    Returns:
        推理结果
    """
    task_start_time = time.time()
    task_info = {
        "task_id": self.request.id,
        "model_version_id": model_version_id,
        "type": "image_inference",
        "started_at": datetime.now().isoformat()
    }
    
    try:
        # 更新任务状态
        update_task_progress(self.request.id, 10, {"stage": "初始化"})
        
        # 获取数据库会话
        db = next(get_db())
        
        # 查询模型版本
        model_version = db.query(ModelVersion).filter(
            ModelVersion.id == model_version_id
        ).first()
        
        if not model_version:
            raise ValueError(f"模型版本不存在: {model_version_id}")
        
        # 更新任务状态
        if task_id:
            task = db.query(InferenceTask).filter(
                InferenceTask.id == task_id
            ).first()
            if task:
                task.status = DBTaskStatus.RUNNING
                task.started_at = datetime.now()
                db.commit()
        
        # 解码图像数据
        update_task_progress(self.request.id, 20, {"stage": "图像解码"})
        image_data = base64.b64decode(image_data)
        image_array = np.frombuffer(image_data, dtype=np.uint8)
        image = cv2.imdecode(image_array, cv2.IMREAD_COLOR)
        
        if image is None:
            raise ValueError("无法解码图像数据")
        
        # 图像预处理
        update_task_progress(self.request.id, 30, {"stage": "图像预处理"})
        preprocessed_image = preprocess_image(
            image,
            input_size=preprocess_config.get("input_size", (640, 640)),
            mean=preprocess_config.get("mean", [0.485, 0.456, 0.406]),
            std=preprocess_config.get("std", [0.229, 0.224, 0.225]),
            normalize=preprocess_config.get("normalize", True),
            to_tensor=preprocess_config.get("to_tensor", True),
            bgr_to_rgb=preprocess_config.get("bgr_to_rgb", True)
        )
        
        # 加载模型
        update_task_progress(self.request.id, 50, {"stage": "模型加载"})
        session = load_model_session(model_version)
        
        # 获取输入输出名称
        input_name = session.get_inputs()[0].name
        output_names = [output.name for output in session.get_outputs()]
        
        # 执行推理
        update_task_progress(self.request.id, 70, {"stage": "执行推理"})
        inference_start_time = time.time()
        outputs = session.run(
            output_names,
            {input_name: preprocessed_image}
        )
        inference_time = time.time() - inference_start_time
        
        # 后处理结果
        update_task_progress(self.request.id, 90, {"stage": "结果后处理"})
        result = process_model_outputs(
            outputs,
            model_version,
            image.shape[:2]
        )
        
        # 记录性能指标
        result["performance"] = {
            "total_time": time.time() - task_start_time,
            "inference_time": inference_time,
            "preprocess_time": (time.time() - task_start_time) - inference_time
        }
        
        # 更新任务状态
        update_task_progress(self.request.id, 100, {"stage": "完成"})
        
        if task_id:
            task = db.query(InferenceTask).filter(
                InferenceTask.id == task_id
            ).first()
            if task:
                task.status = DBTaskStatus.COMPLETED
                task.completed_at = datetime.now()
                task.result = json.dumps(result)
                db.commit()
        
        return result
        
    except Exception as e:
        logger.error(f"图像推理失败: {str(e)}")
        
        # 更新任务状态为失败
        if task_id:
            try:
                db = next(get_db())
                task = db.query(InferenceTask).filter(
                    InferenceTask.id == task_id
                ).first()
                if task:
                    task.status = DBTaskStatus.FAILED
                    task.error_message = str(e)
                    task.completed_at = datetime.now()
                    db.commit()
            except Exception as db_error:
                logger.error(f"更新任务状态失败: {str(db_error)}")
        
        # 重新抛出异常以便Celery记录
        raise


def process_model_outputs(
    outputs: List[np.ndarray],
    model_version: ModelVersion,
    original_shape: tuple
) -> Dict[str, Any]:
    """处理模型输出结果
    
    Args:
        outputs: 模型输出数组列表
        model_version: 模型版本对象
        original_shape: 原始图像形状 (h, w)
        
    Returns:
        处理后的结果字典
    """
    result = {
        "type": model_version.model.task_type,
        "outputs": [],
        "metadata": {
            "model": model_version.name,
            "version": model_version.version,
            "original_shape": original_shape
        }
    }
    
    # 根据任务类型处理输出
    if model_version.model.task_type == "classification":
        # 分类结果处理
        if outputs:
            class_scores = outputs[0]
            
            # 获取类别映射
            class_mapping = json.loads(model_version.class_mapping or "{}")
            
            # 获取top-k预测
            top_k = 5
            top_indices = np.argsort(class_scores)[-top_k:][::-1]
            
            predictions = []
            for idx in top_indices:
                class_id = int(idx)
                predictions.append({
                    "class_id": class_id,
                    "class_name": class_mapping.get(str(class_id), f"Class {class_id}"),
                    "confidence": float(class_scores[idx])
                })
            
            result["outputs"] = predictions
            result["top_prediction"] = predictions[0] if predictions else None
    
    elif model_version.model.task_type == "detection":
        # 目标检测结果处理
        if outputs:
            detections = []
            
            # 获取类别映射
            class_mapping = json.loads(model_version.class_mapping or "{}")
            
            # 处理检测输出 (假设格式为 [x1, y1, x2, y2, confidence, class_id])
            detection_data = outputs[0]
            
            for detection in detection_data:
                if len(detection) >= 6:
                    x1, y1, x2, y2, confidence, class_id = detection[:6]
                    
                    # 过滤低置信度结果
                    if confidence > 0.3:
                        detections.append({
                            "class_id": int(class_id),
                            "class_name": class_mapping.get(str(int(class_id)), f"Class {int(class_id)}"),
                            "confidence": float(confidence),
                            "bbox": {
                                "x1": float(x1),
                                "y1": float(y1),
                                "x2": float(x2),
                                "y2": float(y2),
                                "width": float(x2 - x1),
                                "height": float(y2 - y1)
                            }
                        })
            
            result["outputs"] = detections
            result["detection_count"] = len(detections)
    
    elif model_version.model.task_type == "segmentation":
        # 分割结果处理
        if outputs:
            mask = outputs[0]
            
            # 处理分割掩码
            if len(mask.shape) == 3:
                # 多类分割
                class_indices = np.argmax(mask, axis=0)
            else:
                # 二值分割
                class_indices = (mask > 0.5).astype(np.int32)
            
            # 获取类别映射
            class_mapping = json.loads(model_version.class_mapping or "{}")
            
            # 计算每个类别的像素数
            class_counts = {}
            unique_classes = np.unique(class_indices)
            
            for class_id in unique_classes:
                class_name = class_mapping.get(str(class_id), f"Class {class_id}")
                class_counts[class_name] = int(np.sum(class_indices == class_id))
            
            # 将掩码转换为base64以便传输
            mask_encoded = base64.b64encode(class_indices.tobytes()).decode('utf-8')
            
            result["outputs"] = {
                "mask": mask_encoded,
                "shape": class_indices.shape,
                "dtype": str(class_indices.dtype)
            }
            result["class_distribution"] = class_counts
    
    else:
        # 原始输出
        result["raw_outputs"] = [output.tolist() for output in outputs]
    
    return result


@shared_task(bind=True)
def process_video_inference(
    self,
    model_version_id: int,
    video_path: str,
    preprocess_config: Dict[str, Any],
    frame_interval: int = 1,
    max_frames: int = None,
    task_id: str = None
):
    """处理视频推理
    
    Args:
        model_version_id: 模型版本ID
        video_path: 视频文件路径
        preprocess_config: 预处理配置
        frame_interval: 帧间隔
        max_frames: 最大处理帧数
        task_id: 任务ID
        
    Returns:
        视频推理结果
    """
    task_start_time = time.time()
    
    try:
        # 更新任务状态
        update_task_progress(self.request.id, 10, {"stage": "初始化"})
        
        # 获取数据库会话
        db = next(get_db())
        
        # 查询模型版本
        model_version = db.query(ModelVersion).filter(
            ModelVersion.id == model_version_id
        ).first()
        
        if not model_version:
            raise ValueError(f"模型版本不存在: {model_version_id}")
        
        # 检查视频文件是否存在
        if not os.path.exists(video_path):
            raise FileNotFoundError(f"视频文件不存在: {video_path}")
        
        # 更新任务状态
        if task_id:
            task = db.query(InferenceTask).filter(
                InferenceTask.id == task_id
            ).first()
            if task:
                task.status = DBTaskStatus.RUNNING
                task.started_at = datetime.now()
                db.commit()
        
        # 获取视频信息
        update_task_progress(self.request.id, 20, {"stage": "视频信息获取"})
        video_info = ffmpeg_utils.get_video_info(video_path)
        total_frames = video_info.get("frames", 0)
        fps = video_info.get("fps", 30)
        
        # 加载模型
        update_task_progress(self.request.id, 30, {"stage": "模型加载"})
        session = load_model_session(model_version)
        
        # 获取输入输出名称
        input_name = session.get_inputs()[0].name
        output_names = [output.name for output in session.get_outputs()]
        
        # 处理视频帧
        update_task_progress(self.request.id, 40, {"stage": "视频帧处理"})
        frame_results = []
        inference_times = []
        processed_frames = 0
        total_processed = 0
        
        # 使用ffmpeg提取帧
        for frame_idx, frame in enumerate(ffmpeg_utils.extract_frames(video_path, frame_interval)):
            processed_frames += 1
            
            # 图像预处理
            preprocessed_image = preprocess_image(
                frame,
                input_size=preprocess_config.get("input_size", (640, 640)),
                mean=preprocess_config.get("mean", [0.485, 0.456, 0.406]),
                std=preprocess_config.get("std", [0.229, 0.224, 0.225]),
                normalize=preprocess_config.get("normalize", True),
                to_tensor=preprocess_config.get("to_tensor", True),
                bgr_to_rgb=preprocess_config.get("bgr_to_rgb", True)
            )
            
            # 执行推理
            inference_start_time = time.time()
            outputs = session.run(
                output_names,
                {input_name: preprocessed_image}
            )
            inference_time = time.time() - inference_start_time
            inference_times.append(inference_time)
            
            # 处理结果
            frame_result = process_model_outputs(
                outputs,
                model_version,
                frame.shape[:2]
            )
            
            frame_results.append({
                "frame_idx": frame_idx * frame_interval,
                "timestamp": (frame_idx * frame_interval) / fps,
                "result": frame_result
            })
            
            # 更新进度
            total_processed = min(max_frames, total_frames) if max_frames else total_frames
            progress = 40 + (processed_frames / (total_processed / frame_interval)) * 50
            update_task_progress(self.request.id, min(progress, 90), {
                "stage": "帧处理中",
                "processed_frames": processed_frames,
                "total_frames": total_processed / frame_interval
            })
            
            # 检查是否达到最大帧数
            if max_frames and (frame_idx + 1) * frame_interval >= max_frames:
                break
        
        # 聚合结果
        update_task_progress(self.request.id, 95, {"stage": "结果聚合"})
        aggregated_result = aggregate_video_results(frame_results, model_version)
        
        # 记录性能指标
        aggregated_result["performance"] = {
            "total_time": time.time() - task_start_time,
            "avg_inference_time": np.mean(inference_times) if inference_times else 0,
            "total_frames_processed": processed_frames,
            "fps": processed_frames / (time.time() - task_start_time) if (time.time() - task_start_time) > 0 else 0
        }
        
        # 更新任务状态
        update_task_progress(self.request.id, 100, {"stage": "完成"})
        
        if task_id:
            task = db.query(InferenceTask).filter(
                InferenceTask.id == task_id
            ).first()
            if task:
                task.status = DBTaskStatus.COMPLETED
                task.completed_at = datetime.now()
                task.result = json.dumps(aggregated_result)
                db.commit()
        
        return aggregated_result
        
    except Exception as e:
        logger.error(f"视频推理失败: {str(e)}")
        
        # 更新任务状态为失败
        if task_id:
            try:
                db = next(get_db())
                task = db.query(InferenceTask).filter(
                    InferenceTask.id == task_id
                ).first()
                if task:
                    task.status = DBTaskStatus.FAILED
                    task.error_message = str(e)
                    task.completed_at = datetime.now()
                    db.commit()
            except Exception as db_error:
                logger.error(f"更新任务状态失败: {str(db_error)}")
        
        # 重新抛出异常以便Celery记录
        raise


def aggregate_video_results(
    frame_results: List[Dict[str, Any]],
    model_version: ModelVersion
) -> Dict[str, Any]:
    """聚合视频推理结果
    
    Args:
        frame_results: 帧级别的推理结果
        model_version: 模型版本对象
        
    Returns:
        聚合后的结果
    """
    aggregated = {
        "type": "video_inference",
        "model": model_version.name,
        "version": model_version.version,
        "frame_count": len(frame_results),
        "frames": frame_results
    }
    
    # 根据任务类型进行特殊聚合
    if model_version.model.task_type == "classification":
        # 聚合分类结果
        class_counts = {}
        for frame_result in frame_results:
            if "top_prediction" in frame_result["result"]:
                class_name = frame_result["result"]["top_prediction"]["class_name"]
                class_counts[class_name] = class_counts.get(class_name, 0) + 1
        
        aggregated["dominant_class"] = max(class_counts.items(), key=lambda x: x[1])[0] if class_counts else None
        aggregated["class_distribution"] = class_counts
    
    elif model_version.model.task_type == "detection":
        # 聚合检测结果
        all_detections = []
        class_counts = {}
        
        for frame_result in frame_results:
            detections = frame_result["result"].get("outputs", [])
            all_detections.extend([{
                **det,
                "frame_idx": frame_result["frame_idx"],
                "timestamp": frame_result["timestamp"]
            } for det in detections])
            
            # 统计类别
            for det in detections:
                class_name = det["class_name"]
                class_counts[class_name] = class_counts.get(class_name, 0) + 1
        
        aggregated["total_detections"] = len(all_detections)
        aggregated["all_detections"] = all_detections
        aggregated["class_distribution"] = class_counts
    
    return aggregated


@shared_task(bind=True)
def batch_inference(
    self,
    model_version_id: int,
    items: List[Dict[str, Any]],
    preprocess_config: Dict[str, Any],
    task_id: str = None
):
    """批量推理任务
    
    Args:
        model_version_id: 模型版本ID
        items: 待处理的项目列表，每个项目包含 type (image/video) 和 data (base64路径)
        preprocess_config: 预处理配置
        task_id: 任务ID
        
    Returns:
        批量推理结果
    """
    try:
        # 更新任务状态
        update_task_progress(self.request.id, 10, {"stage": "初始化"})
        
        # 获取数据库会话
        db = next(get_db())
        
        # 查询模型版本
        model_version = db.query(ModelVersion).filter(
            ModelVersion.id == model_version_id
        ).first()
        
        if not model_version:
            raise ValueError(f"模型版本不存在: {model_version_id}")
        
        # 更新任务状态
        if task_id:
            task = db.query(InferenceTask).filter(
                InferenceTask.id == task_id
            ).first()
            if task:
                task.status = DBTaskStatus.RUNNING
                task.started_at = datetime.now()
                db.commit()
        
        # 加载模型
        update_task_progress(self.request.id, 20, {"stage": "模型加载"})
        session = load_model_session(model_version)
        
        # 批量处理
        results = []
        for idx, item in enumerate(items):
            try:
                if item["type"] == "image":
                    # 处理图像
                    image_data = base64.b64decode(item["data"])
                    image_array = np.frombuffer(image_data, dtype=np.uint8)
                    image = cv2.imdecode(image_array, cv2.IMREAD_COLOR)
                    
                    # 预处理
                    preprocessed = preprocess_image(
                        image,
                        input_size=preprocess_config.get("input_size", (640, 640)),
                        mean=preprocess_config.get("mean", [0.485, 0.456, 0.406]),
                        std=preprocess_config.get("std", [0.229, 0.224, 0.225]),
                        normalize=preprocess_config.get("normalize", True),
                        to_tensor=preprocess_config.get("to_tensor", True),
                        bgr_to_rgb=preprocess_config.get("bgr_to_rgb", True)
                    )
                    
                    # 推理
                    input_name = session.get_inputs()[0].name
                    output_names = [output.name for output in session.get_outputs()]
                    outputs = session.run(output_names, {input_name: preprocessed})
                    
                    # 后处理
                    result = process_model_outputs(outputs, model_version, image.shape[:2])
                    results.append({
                        "index": idx,
                        "success": True,
                        "result": result,
                        "error": None
                    })
                
            except Exception as e:
                results.append({
                    "index": idx,
                    "success": False,
                    "result": None,
                    "error": str(e)
                })
            
            # 更新进度
            progress = 20 + (idx / len(items)) * 70
            update_task_progress(self.request.id, min(progress, 90), {
                "stage": "批量处理中",
                "processed": idx + 1,
                "total": len(items)
            })
        
        # 汇总结果
        summary = {
            "total": len(items),
            "successful": sum(1 for r in results if r["success"]),
            "failed": sum(1 for r in results if not r["success"])
        }
        
        # 更新任务状态
        update_task_progress(self.request.id, 100, {"stage": "完成"})
        
        if task_id:
            task = db.query(InferenceTask).filter(
                InferenceTask.id == task_id
            ).first()
            if task:
                task.status = DBTaskStatus.COMPLETED
                task.completed_at = datetime.now()
                task.result = json.dumps({
                    "summary": summary,
                    "results": results
                })
                db.commit()
        
        return {
            "summary": summary,
            "results": results
        }
        
    except Exception as e:
        logger.error(f"批量推理失败: {str(e)}")
        
        # 更新任务状态为失败
        if task_id:
            try:
                db = next(get_db())
                task = db.query(InferenceTask).filter(
                    InferenceTask.id == task_id
                ).first()
                if task:
                    task.status = DBTaskStatus.FAILED
                    task.error_message = str(e)
                    task.completed_at = datetime.now()
                    db.commit()
            except Exception as db_error:
                logger.error(f"更新任务状态失败: {str(db_error)}")
        
        raise


@shared_task(bind=True)
def optimize_model_for_deployment(
    self,
    model_version_id: int,
    optimization_config: Dict[str, Any],
    task_id: str = None
):
    """优化模型用于部署
    
    Args:
        model_version_id: 模型版本ID
        optimization_config: 优化配置
        task_id: 任务ID
        
    Returns:
        优化结果
    """
    try:
        # 更新任务状态
        update_task_progress(self.request.id, 10, {"stage": "初始化"})
        
        # 调用优化服务
        result = optimization_service.optimize_model(
            model_version_id,
            optimization_config,
            progress_callback=lambda p: update_task_progress(self.request.id, p)
        )
        
        # 更新任务状态
        update_task_progress(self.request.id, 100, {"stage": "完成"})
        
        return result
        
    except Exception as e:
        logger.error(f"模型优化失败: {str(e)}")
        raise