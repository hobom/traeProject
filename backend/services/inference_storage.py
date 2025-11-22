import os
import json
import uuid
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional, Tuple
import cv2
import numpy as np
from sqlalchemy.orm import Session
from sqlalchemy import and_, or_
import logging

from models.inference import InferenceResult, InferenceVisualization, ResultAggregation
from schemas.inference import ResultSearchRequest

logger = logging.getLogger(__name__)


class InferenceStorageService:
    """推理结果存储服务类"""
    
    def __init__(self, db: Session, storage_base_dir: str = "/data/inference_results"):
        self.db = db
        self.storage_base_dir = storage_base_dir
        # 创建存储目录
        os.makedirs(os.path.join(storage_base_dir, "frames"), exist_ok=True)
        os.makedirs(os.path.join(storage_base_dir, "thumbnails"), exist_ok=True)
        os.makedirs(os.path.join(storage_base_dir, "visualizations"), exist_ok=True)
    
    def save_inference_result(
        self,
        task_id: int,
        frame_id: int,
        timestamp: float,
        result_data: Dict[str, Any],
        frame: Optional[np.ndarray] = None,
        inference_time_ms: float = 0.0
    ) -> InferenceResult:
        """保存推理结果"""
        try:
            # 计算对象数量和平均置信度
            object_count = 0
            total_confidence = 0.0
            
            if "detections" in result_data:
                detections = result_data["detections"]
                object_count = len(detections)
                
                # 计算平均置信度
                if object_count > 0:
                    total_confidence = sum(detection.get("confidence", 0) for detection in detections)
                    confidence_score = total_confidence / object_count
                else:
                    confidence_score = None
            else:
                confidence_score = None
            
            # 保存处理后的帧
            processed_frame_path = None
            if frame is not None:
                frame_filename = f"task_{task_id}_frame_{frame_id}_{uuid.uuid4().hex}.jpg"
                frame_path = os.path.join(self.storage_base_dir, "frames", frame_filename)
                cv2.imwrite(frame_path, frame)
                processed_frame_path = frame_path
            
            # 创建推理结果记录
            inference_result = InferenceResult(
                task_id=task_id,
                frame_id=frame_id,
                timestamp=timestamp,
                result_data=result_data,
                processed_frame_path=processed_frame_path,
                inference_time_ms=inference_time_ms,
                object_count=object_count,
                confidence_score=confidence_score
            )
            
            self.db.add(inference_result)
            self.db.commit()
            self.db.refresh(inference_result)
            
            # 生成可视化数据
            self._generate_visualizations(inference_result, frame)
            
            # 更新聚合统计
            self._update_aggregation(inference_result)
            
            return inference_result
            
        except Exception as e:
            self.db.rollback()
            logger.error(f"保存推理结果失败: {str(e)}")
            raise
    
    def _generate_visualizations(self, inference_result: InferenceResult, frame: Optional[np.ndarray]):
        """生成推理结果的可视化"""
        if frame is None:
            return
        
        try:
            # 复制原始帧用于不同的可视化
            viz_frame = frame.copy()
            
            # 如果有检测结果，生成边界框可视化
            if "detections" in inference_result.result_data:
                detections = inference_result.result_data["detections"]
                
                # 绘制边界框
                for detection in detections:
                    if "bbox" in detection and "class_name" in detection:
                        bbox = detection["bbox"]
                        class_name = detection["class_name"]
                        confidence = detection.get("confidence", 0)
                        
                        # 绘制矩形框
                        cv2.rectangle(viz_frame, 
                                     (int(bbox[0]), int(bbox[1])), 
                                     (int(bbox[2]), int(bbox[3])), 
                                     (0, 255, 0), 2)
                        
                        # 添加标签
                        label = f"{class_name}: {confidence:.2f}"
                        cv2.putText(viz_frame, label, 
                                   (int(bbox[0]), int(bbox[1]) - 10),
                                   cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 2)
                
                # 保存可视化图像
                viz_filename = f"task_{inference_result.task_id}_frame_{inference_result.frame_id}_bounding_box_{uuid.uuid4().hex}.jpg"
                viz_path = os.path.join(self.storage_base_dir, "visualizations", viz_filename)
                cv2.imwrite(viz_path, viz_frame)
                
                # 生成缩略图
                thumb_filename = f"task_{inference_result.task_id}_frame_{inference_result.frame_id}_thumb_{uuid.uuid4().hex}.jpg"
                thumb_path = os.path.join(self.storage_base_dir, "thumbnails", thumb_filename)
                
                # 调整图像大小为缩略图
                h, w = viz_frame.shape[:2]
                max_size = 320
                if h > max_size or w > max_size:
                    ratio = max_size / max(h, w)
                    new_size = (int(w * ratio), int(h * ratio))
                    thumb_frame = cv2.resize(viz_frame, new_size)
                else:
                    thumb_frame = viz_frame.copy()
                
                cv2.imwrite(thumb_path, thumb_frame)
                
                # 创建可视化记录
                visualization = InferenceVisualization(
                    inference_result_id=inference_result.id,
                    visualization_type="bounding_box",
                    data={"detections": detections},
                    thumbnail_path=thumb_path,
                    full_image_path=viz_path
                )
                
                self.db.add(visualization)
            
            self.db.commit()
            
        except Exception as e:
            logger.error(f"生成可视化失败: {str(e)}")
            # 不影响主要功能，继续执行
            pass
    
    def _update_aggregation(self, inference_result: InferenceResult):
        """更新推理结果聚合统计"""
        try:
            # 生成最近1分钟、5分钟、1小时的聚合数据
            time_windows = [60, 300, 3600]  # 1分钟、5分钟、1小时
            
            for window_seconds in time_windows:
                # 计算时间窗口的开始时间
                window_start = datetime.utcnow() - timedelta(seconds=window_seconds)
                
                # 查找或创建聚合记录
                aggregation = self.db.query(ResultAggregation).filter(
                    and_(
                        ResultAggregation.task_id == inference_result.task_id,
                        ResultAggregation.time_window_seconds == window_seconds,
                        ResultAggregation.timestamp >= window_start
                    )
                ).first()
                
                if not aggregation:
                    # 创建新的聚合记录
                    aggregation = ResultAggregation(
                        task_id=inference_result.task_id,
                        time_window_seconds=window_seconds,
                        timestamp=datetime.utcnow(),
                        total_objects=0,
                        object_type_counts={},
                        avg_confidence=0.0,
                        inference_count=0,
                        avg_inference_time_ms=0.0
                    )
                    self.db.add(aggregation)
                
                # 更新聚合数据
                aggregation.inference_count += 1
                aggregation.total_objects += inference_result.object_count
                
                # 更新各类别对象数量
                if "detections" in inference_result.result_data:
                    detections = inference_result.result_data["detections"]
                    for detection in detections:
                        class_name = detection.get("class_name", "unknown")
                        aggregation.object_type_counts[class_name] = \
                            aggregation.object_type_counts.get(class_name, 0) + 1
                
                # 更新平均置信度
                if inference_result.confidence_score:
                    old_total_confidence = aggregation.avg_confidence * (aggregation.inference_count - 1)
                    new_total_confidence = old_total_confidence + inference_result.confidence_score
                    aggregation.avg_confidence = new_total_confidence / aggregation.inference_count
                
                # 更新平均推理时间
                old_total_time = aggregation.avg_inference_time_ms * (aggregation.inference_count - 1)
                new_total_time = old_total_time + inference_result.inference_time_ms
                aggregation.avg_inference_time_ms = new_total_time / aggregation.inference_count
            
            self.db.commit()
            
        except Exception as e:
            self.db.rollback()
            logger.error(f"更新聚合统计失败: {str(e)}")
            # 不影响主要功能，继续执行
            pass
    
    def get_inference_result(self, result_id: int) -> Optional[InferenceResult]:
        """获取推理结果详情"""
        return self.db.query(InferenceResult).filter(InferenceResult.id == result_id).first()
    
    def get_inference_results_by_task(
        self,
        task_id: int,
        skip: int = 0,
        limit: int = 100,
        start_timestamp: Optional[float] = None,
        end_timestamp: Optional[float] = None
    ) -> List[InferenceResult]:
        """获取任务的推理结果列表"""
        query = self.db.query(InferenceResult).filter(InferenceResult.task_id == task_id)
        
        if start_timestamp is not None:
            query = query.filter(InferenceResult.timestamp >= start_timestamp)
        
        if end_timestamp is not None:
            query = query.filter(InferenceResult.timestamp <= end_timestamp)
        
        return query.order_by(InferenceResult.timestamp.desc()).offset(skip).limit(limit).all()
    
    def search_inference_results(self, search_request: ResultSearchRequest) -> Tuple[List[InferenceResult], int]:
        """搜索推理结果"""
        query = self.db.query(InferenceResult)
        
        # 应用过滤条件
        if search_request.task_ids:
            query = query.filter(InferenceResult.task_id.in_(search_request.task_ids))
        
        if search_request.start_time:
            # 将datetime转换为timestamp进行比较
            start_timestamp = search_request.start_time.timestamp()
            query = query.filter(InferenceResult.timestamp >= start_timestamp)
        
        if search_request.end_time:
            end_timestamp = search_request.end_time.timestamp()
            query = query.filter(InferenceResult.timestamp <= end_timestamp)
        
        if search_request.object_types:
            # 使用JSON_CONTAINS或类似功能查询JSON字段
            # 这里使用一个简单的实现，实际可能需要根据数据库类型调整
            type_filters = []
            for obj_type in search_request.object_types:
                # 这是一个简化的实现，实际应该使用数据库特定的JSON查询
                # 这里假设数据库支持JSON查询
                type_filters.append(InferenceResult.result_data.contains({"detections": [{"class_name": obj_type}]}))
            
            if type_filters:
                query = query.filter(or_(*type_filters))
        
        if search_request.confidence_range:
            min_conf = search_request.confidence_range.get("min")
            max_conf = search_request.confidence_range.get("max")
            
            if min_conf is not None:
                query = query.filter(InferenceResult.confidence_score >= min_conf)
            
            if max_conf is not None:
                query = query.filter(InferenceResult.confidence_score <= max_conf)
        
        if search_request.object_count_range:
            min_count = search_request.object_count_range.get("min")
            max_count = search_request.object_count_range.get("max")
            
            if min_count is not None:
                query = query.filter(InferenceResult.object_count >= min_count)
            
            if max_count is not None:
                query = query.filter(InferenceResult.object_count <= max_count)
        
        # 获取总数
        total_count = query.count()
        
        # 应用分页并排序
        results = query.order_by(InferenceResult.timestamp.desc()).offset(search_request.skip).limit(search_request.limit).all()
        
        return results, total_count
    
    def get_result_aggregations(self, task_id: int, window_seconds: Optional[int] = None) -> List[ResultAggregation]:
        """获取推理结果聚合统计"""
        query = self.db.query(ResultAggregation).filter(ResultAggregation.task_id == task_id)
        
        if window_seconds is not None:
            query = query.filter(ResultAggregation.time_window_seconds == window_seconds)
        
        return query.order_by(ResultAggregation.timestamp.desc()).all()
    
    def get_visualizations(self, inference_result_id: int) -> List[InferenceVisualization]:
        """获取推理结果的可视化数据"""
        return self.db.query(InferenceVisualization).filter(
            InferenceVisualization.inference_result_id == inference_result_id
        ).all()
    
    def delete_old_results(self, task_id: int, days_to_keep: int = 7):
        """删除指定天数之前的推理结果"""
        try:
            cutoff_date = datetime.utcnow() - timedelta(days=days_to_keep)
            cutoff_timestamp = cutoff_date.timestamp()
            
            # 查找所有要删除的结果
            old_results = self.db.query(InferenceResult).filter(
                and_(
                    InferenceResult.task_id == task_id,
                    InferenceResult.timestamp < cutoff_timestamp
                )
            ).all()
            
            # 删除关联的文件
            for result in old_results:
                # 删除处理后的帧
                if result.processed_frame_path and os.path.exists(result.processed_frame_path):
                    try:
                        os.remove(result.processed_frame_path)
                    except Exception as e:
                        logger.error(f"删除帧文件失败 {result.processed_frame_path}: {str(e)}")
                
                # 获取并删除可视化文件
                visualizations = self.get_visualizations(result.id)
                for viz in visualizations:
                    if viz.thumbnail_path and os.path.exists(viz.thumbnail_path):
                        try:
                            os.remove(viz.thumbnail_path)
                        except Exception as e:
                            logger.error(f"删除缩略图失败 {viz.thumbnail_path}: {str(e)}")
                    
                    if viz.full_image_path and os.path.exists(viz.full_image_path):
                        try:
                            os.remove(viz.full_image_path)
                        except Exception as e:
                            logger.error(f"删除可视化图像失败 {viz.full_image_path}: {str(e)}")
            
            # 批量删除数据库记录（会级联删除相关的可视化记录）
            self.db.query(InferenceResult).filter(
                and_(
                    InferenceResult.task_id == task_id,
                    InferenceResult.timestamp < cutoff_timestamp
                )
            ).delete()
            
            self.db.commit()
            logger.info(f"已删除任务 {task_id} 的 {len(old_results)} 条过期推理结果")
            
        except Exception as e:
            self.db.rollback()
            logger.error(f"删除过期结果失败: {str(e)}")
            raise


# 工具函数：生成热力图
def generate_heatmap(detections: List[Dict[str, Any]], frame_shape: Tuple[int, int]) -> np.ndarray:
    """基于检测结果生成热力图"""
    # 创建一个空白热力图
    heatmap = np.zeros((frame_shape[0], frame_shape[1]), dtype=np.float32)
    
    # 对每个检测框，在热力图上增加权重
    for detection in detections:
        if "bbox" in detection:
            bbox = detection["bbox"]
            confidence = detection.get("confidence", 1.0)
            
            # 提取边界框坐标
            x1, y1, x2, y2 = map(int, bbox)
            
            # 确保坐标在图像范围内
            x1 = max(0, x1)
            y1 = max(0, y1)
            x2 = min(frame_shape[1], x2)
            y2 = min(frame_shape[0], y2)
            
            # 在热力图上增加该区域的权重
            heatmap[y1:y2, x1:x2] += confidence
    
    # 归一化热力图
    if np.max(heatmap) > 0:
        heatmap = heatmap / np.max(heatmap)
    
    # 转换为彩色热力图
    heatmap = cv2.applyColorMap(np.uint8(255 * heatmap), cv2.COLORMAP_JET)
    
    return heatmap