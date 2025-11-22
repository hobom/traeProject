from fastapi import APIRouter, Depends, HTTPException, Query, UploadFile, File
from sqlalchemy.orm import Session
from sqlalchemy import and_, func
from typing import List, Optional
import logging

from core.database import get_db
from models.inference import InferenceTask, InferenceResult
from schemas.inference import (
    InferenceResultResponse,
    InferenceVisualizationResponse,
    ResultAggregationResponse,
    InferenceResultDetailResponse,
    InferenceResultListQuery,
    ResultSearchRequest
)
from services.inference_storage import InferenceStorageService
from api.deps import get_current_user, get_current_active_user
from models.user import User

logger = logging.getLogger(__name__)
router = APIRouter()


@router.get("/", response_model=List[InferenceResultResponse])
def get_inference_results(
    task_id: Optional[int] = Query(None, description="任务ID"),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=100),
    start_timestamp: Optional[float] = Query(None, description="开始时间戳"),
    end_timestamp: Optional[float] = Query(None, description="结束时间戳"),
    min_confidence: Optional[float] = Query(None, ge=0, le=1, description="最小置信度"),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """获取推理结果列表，支持按任务ID、时间范围和置信度筛选"""
    try:
        storage_service = InferenceStorageService(db)
        
        if task_id:
            # 检查用户是否有权限访问该任务
            task = db.query(InferenceTask).filter(
                InferenceTask.id == task_id
            ).first()
            
            if not task:
                raise HTTPException(status_code=404, detail="任务不存在")
            
            # 检查权限（管理员可以访问所有任务，普通用户只能访问自己创建的任务）
            if not current_user.is_admin and task.creator_id != current_user.id:
                raise HTTPException(status_code=403, detail="无权访问该任务的推理结果")
            
            # 获取指定任务的推理结果
            results = storage_service.get_inference_results_by_task(
                task_id=task_id,
                skip=skip,
                limit=limit,
                start_timestamp=start_timestamp,
                end_timestamp=end_timestamp
            )
        else:
            # 获取用户有权访问的所有任务的推理结果
            if current_user.is_admin:
                # 管理员可以访问所有任务
                query = db.query(InferenceResult)
            else:
                # 普通用户只能访问自己创建的任务的结果
                query = db.query(InferenceResult).join(InferenceTask).filter(
                    InferenceTask.creator_id == current_user.id
                )
            
            # 应用筛选条件
            if start_timestamp is not None:
                query = query.filter(InferenceResult.timestamp >= start_timestamp)
            
            if end_timestamp is not None:
                query = query.filter(InferenceResult.timestamp <= end_timestamp)
            
            if min_confidence is not None:
                query = query.filter(InferenceResult.confidence_score >= min_confidence)
            
            # 执行查询
            results = query.order_by(InferenceResult.timestamp.desc()).offset(skip).limit(limit).all()
        
        # 转换为响应模型
        return [InferenceResultResponse.from_orm(result) for result in results]
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"获取推理结果列表失败: {str(e)}")
        raise HTTPException(status_code=500, detail="获取推理结果列表失败")


@router.get("/{result_id}", response_model=InferenceResultDetailResponse)
def get_inference_result_detail(
    result_id: int,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """获取推理结果详情，包括可视化数据"""
    try:
        storage_service = InferenceStorageService(db)
        
        # 获取推理结果
        result = storage_service.get_inference_result(result_id)
        if not result:
            raise HTTPException(status_code=404, detail="推理结果不存在")
        
        # 检查权限
        task = result.task
        if not current_user.is_admin and task.creator_id != current_user.id:
            raise HTTPException(status_code=403, detail="无权访问该推理结果")
        
        # 获取可视化数据
        visualizations = storage_service.get_visualizations(result_id)
        
        # 转换为响应模型
        return InferenceResultDetailResponse(
            result=InferenceResultResponse.from_orm(result),
            visualizations=[InferenceVisualizationResponse.from_orm(viz) for viz in visualizations]
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"获取推理结果详情失败: {str(e)}")
        raise HTTPException(status_code=500, detail="获取推理结果详情失败")


@router.post("/search", response_model=dict)
def search_inference_results(
    search_request: ResultSearchRequest,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """高级搜索推理结果"""
    try:
        storage_service = InferenceStorageService(db)
        
        # 检查任务权限
        if search_request.task_ids:
            if not current_user.is_admin:
                # 验证用户是否有权限访问这些任务
                user_tasks = db.query(InferenceTask.id).filter(
                    InferenceTask.creator_id == current_user.id
                ).all()
                user_task_ids = [task.id for task in user_tasks]
                
                # 检查是否有不在用户权限范围内的任务ID
                unauthorized_tasks = set(search_request.task_ids) - set(user_task_ids)
                if unauthorized_tasks:
                    raise HTTPException(status_code=403, detail="无权访问部分任务的推理结果")
        else:
            # 如果没有指定任务ID，限制为用户有权访问的任务
            if not current_user.is_admin:
                user_tasks = db.query(InferenceTask.id).filter(
                    InferenceTask.creator_id == current_user.id
                ).all()
                user_task_ids = [task.id for task in user_tasks]
                
                if not user_task_ids:
                    return {"results": [], "total_count": 0}
                
                search_request.task_ids = user_task_ids
        
        # 执行搜索
        results, total_count = storage_service.search_inference_results(search_request)
        
        # 转换为响应模型
        return {
            "results": [InferenceResultResponse.from_orm(result) for result in results],
            "total_count": total_count
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"搜索推理结果失败: {str(e)}")
        raise HTTPException(status_code=500, detail="搜索推理结果失败")


@router.get("/{task_id}/aggregations", response_model=List[ResultAggregationResponse])
def get_result_aggregations(
    task_id: int,
    window_seconds: Optional[int] = Query(None, description="时间窗口（秒）"),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """获取推理结果聚合统计"""
    try:
        # 检查任务是否存在
        task = db.query(InferenceTask).filter(InferenceTask.id == task_id).first()
        if not task:
            raise HTTPException(status_code=404, detail="任务不存在")
        
        # 检查权限
        if not current_user.is_admin and task.creator_id != current_user.id:
            raise HTTPException(status_code=403, detail="无权访问该任务的聚合统计")
        
        # 获取聚合统计
        storage_service = InferenceStorageService(db)
        aggregations = storage_service.get_result_aggregations(task_id, window_seconds)
        
        # 转换为响应模型
        return [ResultAggregationResponse.from_orm(agg) for agg in aggregations]
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"获取聚合统计失败: {str(e)}")
        raise HTTPException(status_code=500, detail="获取聚合统计失败")


@router.delete("/{task_id}/cleanup")
def cleanup_old_results(
    task_id: int,
    days_to_keep: int = Query(7, ge=1, le=365, description="保留天数"),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """清理过期的推理结果"""
    try:
        # 检查任务是否存在
        task = db.query(InferenceTask).filter(InferenceTask.id == task_id).first()
        if not task:
            raise HTTPException(status_code=404, detail="任务不存在")
        
        # 检查权限（只有任务创建者或管理员可以清理结果）
        if not current_user.is_admin and task.creator_id != current_user.id:
            raise HTTPException(status_code=403, detail="无权清理该任务的推理结果")
        
        # 执行清理
        storage_service = InferenceStorageService(db)
        storage_service.delete_old_results(task_id, days_to_keep)
        
        return {"message": f"已成功清理{days_to_keep}天前的推理结果"}
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"清理过期结果失败: {str(e)}")
        raise HTTPException(status_code=500, detail="清理过期结果失败")


@router.get("/{task_id}/statistics", response_model=dict)
def get_task_statistics(
    task_id: int,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """获取任务的详细统计信息"""
    try:
        # 检查任务是否存在
        task = db.query(InferenceTask).filter(InferenceTask.id == task_id).first()
        if not task:
            raise HTTPException(status_code=404, detail="任务不存在")
        
        # 检查权限
        if not current_user.is_admin and task.creator_id != current_user.id:
            raise HTTPException(status_code=403, detail="无权访问该任务的统计信息")
        
        # 获取统计数据
        # 总推理次数
        total_results = db.query(InferenceResult).filter(
            InferenceResult.task_id == task_id
        ).count()
        
        # 成功检测到对象的结果数
        object_detections = db.query(InferenceResult).filter(
            and_(
                InferenceResult.task_id == task_id,
                InferenceResult.object_count > 0
            )
        ).count()
        
        # 平均对象数量
        avg_objects_result = db.query(func.avg(InferenceResult.object_count)).filter(
            InferenceResult.task_id == task_id
        ).scalar()
        avg_objects = float(avg_objects_result) if avg_objects_result else 0.0
        
        # 平均置信度
        avg_confidence_result = db.query(func.avg(InferenceResult.confidence_score)).filter(
            InferenceResult.task_id == task_id
        ).scalar()
        avg_confidence = float(avg_confidence_result) if avg_confidence_result else 0.0
        
        # 平均推理时间
        avg_inference_time_result = db.query(func.avg(InferenceResult.inference_time_ms)).filter(
            InferenceResult.task_id == task_id
        ).scalar()
        avg_inference_time = float(avg_inference_time_result) if avg_inference_time_result else 0.0
        
        # 最近的推理结果
        latest_result = db.query(InferenceResult).filter(
            InferenceResult.task_id == task_id
        ).order_by(InferenceResult.timestamp.desc()).first()
        
        # 生成统计响应
        return {
            "task_id": task_id,
            "total_inferences": total_results,
            "object_detection_rate": object_detections / total_results if total_results > 0 else 0.0,
            "avg_objects_per_inference": avg_objects,
            "avg_confidence": avg_confidence,
            "avg_inference_time_ms": avg_inference_time,
            "latest_inference_timestamp": latest_result.timestamp if latest_result else None,
            "has_latest_result": latest_result is not None
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"获取任务统计信息失败: {str(e)}")
        raise HTTPException(status_code=500, detail="获取任务统计信息失败")


# 需要导入func
def add_imports():
    """在部署前手动添加缺少的导入"""
    # 在文件顶部添加：from sqlalchemy import and_, func
    pass