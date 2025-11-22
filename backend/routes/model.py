from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, Query
from sqlalchemy.orm import Session
from typing import List, Optional, Dict, Any
import os
import shutil
from datetime import datetime
import logging

from core.database import get_db
from routes.auth import get_current_active_user, check_permissions
from models.user import User, Role
from models.model import Model, ModelVersion, ModelStatus, ModelFormat, DataType, TaskType
from schemas.model import (
    ModelCreate, ModelUpdate, ModelResponse, ModelVersionResponse,
    ModelUploadResponse, ModelTestRequest, ModelTestResultResponse
)
from services.model.model_service import ModelService
from services.model.optimization_service import ModelOptimizationService
from services.model.test_service import ModelTestService
from models.model import ModelTestResult
from utils.file_utils import validate_file_extension, generate_unique_filename

logger = logging.getLogger(__name__)

# 创建路由器
model_router = APIRouter(prefix="/models", tags=["models"])

# 配置
MODEL_STORAGE_PATH = os.environ.get("MODEL_STORAGE_PATH", "/app/models")
TEST_DATA_PATH = os.environ.get("TEST_DATA_PATH", "/app/test_data")
MAX_MODEL_SIZE_MB = 500  # 最大模型文件大小
ALLOWED_MODEL_EXTENSIONS = [".pt", ".pth", ".onnx", ".engine"]  # 允许的模型文件扩展名

# 创建服务实例
model_service = ModelService(MODEL_STORAGE_PATH)
optimization_service = ModelOptimizationService()
test_service = ModelTestService(MODEL_STORAGE_PATH, TEST_DATA_PATH)


@model_router.post("/", response_model=ModelResponse, status_code=201)
async def create_model(
    name: str = Form(...),
    description: Optional[str] = Form(None),
    task_type: str = Form(...),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """
    上传并创建新模型
    
    Args:
        name: 模型名称
        description: 模型描述
        task_type: 任务类型 (classification, detection, segmentation等)
        file: 模型文件
        db: 数据库会话
        current_user: 当前用户
        
    Returns:
        模型信息
    """
    # 检查权限（操作员及以上可以上传模型）
    check_permissions(current_user, Role.OPERATOR)
    
    # 验证文件扩展名
    if not validate_file_extension(file.filename, ALLOWED_MODEL_EXTENSIONS):
        raise HTTPException(
            status_code=400,
            detail=f"不支持的文件格式。允许的格式: {', '.join(ALLOWED_MODEL_EXTENSIONS)}"
        )
    
    # 检查文件大小
    contents = await file.read()
    if len(contents) > MAX_MODEL_SIZE_MB * 1024 * 1024:
        raise HTTPException(
            status_code=400,
            detail=f"文件大小超过限制 ({MAX_MODEL_SIZE_MB}MB)"
        )
    
    try:
        # 检测模型格式
        model_format = model_service.detect_model_format_from_bytes(contents)
        if not model_format:
            raise HTTPException(
                status_code=400,
                detail="无法识别模型格式"
            )
        
        # 创建模型记录
        model = Model(
            name=name,
            description=description,
            task_type=task_type,
            creator_id=current_user.id,
            created_at=datetime.utcnow(),
            status=ModelStatus.PENDING
        )
        db.add(model)
        db.commit()
        db.refresh(model)
        
        # 创建模型目录
        model_dir = os.path.join(MODEL_STORAGE_PATH, str(model.id))
        os.makedirs(model_dir, exist_ok=True)
        
        # 保存模型文件
        filename = generate_unique_filename(file.filename)
        file_path = os.path.join(model_dir, filename)
        
        with open(file_path, "wb") as f:
            f.write(contents)
        
        # 创建版本记录
        version = ModelVersion(
            model_id=model.id,
            version="1.0.0",
            file_path=file_path,
            file_size=os.path.getsize(file_path),
            format=model_format,
            creator_id=current_user.id,
            created_at=datetime.utcnow()
        )
        db.add(version)
        
        # 更新模型状态
        model.status = ModelStatus.ACTIVE
        model.latest_version_id = version.id
        
        db.commit()
        db.refresh(model)
        
        logger.info(f"模型上传成功: {model.name} (ID: {model.id})")
        
        return model
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        logger.error(f"模型上传失败: {str(e)}")
        raise HTTPException(status_code=500, detail=f"模型上传失败: {str(e)}")

# 保持原有上传端点的兼容性
@model_router.post("/upload", response_model=ModelUploadResponse)
async def upload_model(
    name: str = Form(...),
    description: Optional[str] = Form(None),
    task_type: TaskType = Form(...),
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """上传模型文件（兼容性端点）"""
    # 调用新的创建模型端点
    model = await create_model(name, description, task_type, file, db, current_user)
    
    return ModelUploadResponse(
        id=model.id,
        name=model.name,
        format=model.format.value if hasattr(model.format, 'value') else model.format,
        status=model.status.value if hasattr(model.status, 'value') else model.status,
        created_at=model.created_at
    )


@model_router.get("/", response_model=List[ModelResponse])
async def get_models(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    status: Optional[ModelStatus] = None,
    format: Optional[ModelFormat] = None,
    task_type: Optional[TaskType] = None,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """获取模型列表"""
    # 查询条件
    filters = {}
    if status:
        filters["status"] = status
    if format:
        filters["format"] = format
    if task_type:
        filters["task_type"] = task_type
    
    # 查询模型
    models = db.query(Model).filter_by(**filters).offset(skip).limit(limit).all()
    
    return [
        ModelResponse(
            id=model.id,
            name=model.name,
            description=model.description,
            format=model.format.value,
            status=model.status.value,
            data_type=model.data_type.value,
            task_type=model.task_type.value,
            input_shape=model.input_shape,
            output_shape=model.output_shape,
            version=model.version,
            is_default=model.is_default,
            creator_id=model.creator_id,
            created_at=model.created_at
        ) for model in models
    ]


@model_router.get("/{model_id}", response_model=ModelResponse)
async def get_model(
    model_id: int,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """获取模型详情"""
    model = db.query(Model).filter(Model.id == model_id).first()
    if not model:
        raise HTTPException(status_code=404, detail="Model not found")
    
    return ModelResponse(
        id=model.id,
        name=model.name,
        description=model.description,
        format=model.format.value,
        status=model.status.value,
        data_type=model.data_type.value,
        task_type=model.task_type.value,
        input_shape=model.input_shape,
        output_shape=model.output_shape,
        version=model.version,
        is_default=model.is_default,
        creator_id=model.creator_id,
        created_at=model.created_at
    )


@model_router.put("/{model_id}", response_model=ModelResponse)
async def update_model(
    model_id: int,
    model_update: ModelUpdate,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """更新模型信息"""
    # 检查权限（管理员及以上可以更新模型）
    check_permissions(current_user, Role.ADMIN)
    
    model = db.query(Model).filter(Model.id == model_id).first()
    if not model:
        raise HTTPException(status_code=404, detail="Model not found")
    
    # 更新模型信息
    update_data = model_update.dict(exclude_unset=True)
    for field, value in update_data.items():
        setattr(model, field, value)
    
    db.commit()
    db.refresh(model)
    
    return ModelResponse(
        id=model.id,
        name=model.name,
        description=model.description,
        format=model.format.value,
        status=model.status.value,
        data_type=model.data_type.value,
        task_type=model.task_type.value,
        input_shape=model.input_shape,
        output_shape=model.output_shape,
        version=model.version,
        is_default=model.is_default,
        creator_id=model.creator_id,
        created_at=model.created_at
    )


@model_router.delete("/{model_id}")
async def delete_model(
    model_id: int,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """删除模型"""
    # 检查权限（管理员及以上可以删除模型）
    check_permissions(current_user, Role.ADMIN)
    
    model = db.query(Model).filter(Model.id == model_id).first()
    if not model:
        raise HTTPException(status_code=404, detail="Model not found")
    
    # 删除模型文件
    try:
        if os.path.exists(model.file_path):
            os.remove(model.file_path)
        if model.original_file_path and os.path.exists(model.original_file_path):
            os.remove(model.original_file_path)
    except Exception as e:
        print(f"Error deleting model files: {e}")
    
    # 删除模型记录
    db.delete(model)
    db.commit()
    
    return {"message": "Model deleted successfully"}


@model_router.post("/{model_id}/test", response_model=Dict[str, Any])
async def test_model(
    model_id: int,
    test_request: ModelTestRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """测试模型（兼容性端点）"""
    # 检查权限（操作员及以上可以测试模型）
    check_permissions(current_user, Role.OPERATOR)
    
    model = db.query(Model).filter(Model.id == model_id).first()
    if not model:
        raise HTTPException(status_code=404, detail="Model not found")
    
    try:
        # 调用服务层测试模型
        result = model_service.test_model(
            model=model,
            image_paths=test_request.image_paths,
            test_type=test_request.test_type
        )
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@model_router.post("/{model_id}/test-file", response_model=ModelTestResultResponse)
async def test_model_with_file(
    model_id: int,
    test_image: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """
    测试模型性能（上传测试图像）
    
    Args:
        model_id: 模型ID
        test_image: 测试图像
        db: 数据库会话
        current_user: 当前用户
        
    Returns:
        测试结果
    """
    # 获取模型和最新版本
    model = db.query(Model).filter(Model.id == model_id).first()
    if not model:
        raise HTTPException(status_code=404, detail="模型不存在")
    
    version = db.query(ModelVersion).filter(ModelVersion.id == model.latest_version_id).first()
    if not version:
        raise HTTPException(status_code=404, detail="模型版本不存在")
    
    # 保存测试图像
    test_image_dir = os.path.join(TEST_DATA_PATH, "images", str(model_id))
    os.makedirs(test_image_dir, exist_ok=True)
    
    image_filename = generate_unique_filename(test_image.filename)
    image_path = os.path.join(test_image_dir, image_filename)
    
    try:
        # 保存上传的测试图像
        contents = await test_image.read()
        with open(image_path, "wb") as f:
            f.write(contents)
        
        # 运行模型测试
        test_results = test_service.run_model_test(version.file_path, image_path)
        
        # 可视化测试结果
        visualization_path = test_service.visualize_results(test_results)
        
        # 保存测试结果
        test_result = ModelTestResult(
            model_id=model_id,
            model_version_id=version.id,
            test_image_path=image_path,
            visualization_path=visualization_path,
            inference_time_ms=test_results.get("inference_time_ms", 0),
            test_results=test_results,
            created_by=current_user.id,
            created_at=datetime.utcnow()
        )
        db.add(test_result)
        db.commit()
        db.refresh(test_result)
        
        logger.info(f"模型测试成功: {model_id}")
        return test_result
    except Exception as e:
        db.rollback()
        logger.error(f"模型测试失败: {str(e)}")
        raise HTTPException(status_code=500, detail=f"模型测试失败: {str(e)}")


@model_router.post("/{model_id}/optimize", response_model=Dict[str, Any])
async def optimize_model(
    model_id: int,
    optimization_level: str = Form(Query(..., regex="^(basic|advanced|aggressive)$")),
    target_precision: str = Form(Query(None, regex="^(fp32|fp16|int8)$")),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """
    优化模型
    
    Args:
        model_id: 模型ID
        optimization_level: 优化级别 (basic, advanced, aggressive)
        target_precision: 目标精度 (fp32, fp16, int8)
        db: 数据库会话
        current_user: 当前用户
        
    Returns:
        优化结果
    """
    # 检查权限（操作员及以上可以优化模型）
    check_permissions(current_user, Role.OPERATOR)
    
    # 获取模型和最新版本
    model = db.query(Model).filter(Model.id == model_id).first()
    if not model:
        raise HTTPException(status_code=404, detail="模型不存在")
    
    version = db.query(ModelVersion).filter(ModelVersion.id == model.latest_version_id).first()
    if not version:
        raise HTTPException(status_code=404, detail="模型版本不存在")
    
    try:
        # 执行模型优化
        optimization_config = {
            "optimization_level": optimization_level,
            "target_precision": target_precision
        }
        
        # 根据模型格式选择优化方法
        if version.format == ModelFormat.PYTORCH:
            optimized_path = optimization_service.optimize_pytorch_model(
                version.file_path, 
                optimization_config
            )
        elif version.format == ModelFormat.ONNX:
            optimized_path = optimization_service.optimize_onnx_model(
                version.file_path, 
                optimization_config
            )
        else:
            raise HTTPException(
                status_code=400,
                detail=f"不支持优化此格式的模型: {version.format}"
            )
        
        # 创建新版本记录
        new_version_number = f"{float(version.version) + 0.1:.1f}"
        optimized_version = ModelVersion(
            model_id=model_id,
            version=new_version_number,
            file_path=optimized_path,
            file_size=os.path.getsize(optimized_path),
            format=version.format,
            is_optimized=True,
            optimization_config=optimization_config,
            created_by=current_user.id,
            created_at=datetime.utcnow()
        )
        db.add(optimized_version)
        
        # 更新模型的最新版本
        model.latest_version_id = optimized_version.id
        
        db.commit()
        db.refresh(optimized_version)
        
        # 获取优化前后的性能对比
        original_size = os.path.getsize(version.file_path) / (1024 * 1024)  # MB
        optimized_size = os.path.getsize(optimized_path) / (1024 * 1024)  # MB
        size_reduction = ((original_size - optimized_size) / original_size) * 100
        
        result = {
            "model_id": model_id,
            "original_version": version.version,
            "optimized_version": new_version_number,
            "original_size_mb": round(original_size, 2),
            "optimized_size_mb": round(optimized_size, 2),
            "size_reduction_percent": round(size_reduction, 2),
            "optimization_config": optimization_config,
            "optimized_version_id": optimized_version.id
        }
        
        logger.info(f"模型优化成功: {model_id}")
        return result
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        logger.error(f"模型优化失败: {str(e)}")
        raise HTTPException(status_code=500, detail=f"模型优化失败: {str(e)}")


@model_router.post("/{model_id}/evaluate", response_model=Dict[str, Any])
async def evaluate_model(
    model_id: int,
    dataset_path: str = Form(...),
    metrics: List[str] = Form(["accuracy", "precision", "recall", "f1"]),
    batch_size: int = Form(1),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """
    评估模型性能
    
    Args:
        model_id: 模型ID
        dataset_path: 评估数据集路径
        metrics: 评估指标列表
        batch_size: 批次大小
        db: 数据库会话
        current_user: 当前用户
        
    Returns:
        评估结果
    """
    # 检查权限（操作员及以上可以评估模型）
    check_permissions(current_user, Role.OPERATOR)
    
    # 获取模型和最新版本
    model = db.query(Model).filter(Model.id == model_id).first()
    if not model:
        raise HTTPException(status_code=404, detail="模型不存在")
    
    version = db.query(ModelVersion).filter(ModelVersion.id == model.latest_version_id).first()
    if not version:
        raise HTTPException(status_code=404, detail="模型版本不存在")
    
    # 验证数据集路径存在
    if not os.path.exists(dataset_path) or not os.path.isdir(dataset_path):
        raise HTTPException(
            status_code=400,
            detail=f"数据集路径不存在或不是目录: {dataset_path}"
        )
    
    try:
        # 执行模型评估
        evaluation_results = test_service.evaluate_model(
            version.file_path,
            dataset_path,
            batch_size=batch_size,
            metrics=metrics
        )
        
        logger.info(f"模型评估完成: {model_id}")
        return evaluation_results
    except Exception as e:
        logger.error(f"模型评估失败: {str(e)}")
        raise HTTPException(status_code=500, detail=f"模型评估失败: {str(e)}")


@model_router.post("/{model_id}/validate-compatibility", response_model=Dict[str, Any])
async def validate_model_compatibility(
    model_id: int,
    target_platform: str = Form(Query(..., regex="^(cuda|cpu|jetson|mobile)$")),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """
    验证模型与目标平台的兼容性
    
    Args:
        model_id: 模型ID
        target_platform: 目标平台 (cuda, cpu, jetson, mobile)
        db: 数据库会话
        current_user: 当前用户
        
    Returns:
        兼容性验证结果
    """
    # 获取模型和最新版本
    model = db.query(Model).filter(Model.id == model_id).first()
    if not model:
        raise HTTPException(status_code=404, detail="模型不存在")
    
    version = db.query(ModelVersion).filter(ModelVersion.id == model.latest_version_id).first()
    if not version:
        raise HTTPException(status_code=404, detail="模型版本不存在")
    
    try:
        # 验证兼容性
        compatibility_results = test_service.validate_model_compatibility(
            version.file_path,
            target_platform
        )
        
        logger.info(f"模型兼容性验证完成: {model_id} -> {target_platform}")
        return compatibility_results
    except Exception as e:
        logger.error(f"模型兼容性验证失败: {str(e)}")
        raise HTTPException(status_code=500, detail=f"模型兼容性验证失败: {str(e)}")


@model_router.get("/{model_id}/versions", response_model=List[ModelVersionResponse])
async def get_model_versions(
    model_id: int,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """获取模型版本列表"""
    versions = db.query(ModelVersion).filter(ModelVersion.model_id == model_id).order_by(ModelVersion.created_at.desc()).all()
    
    return [
        ModelVersionResponse(
            id=version.id,
            model_id=version.model_id,
            version=version.version,
            format=version.format.value if hasattr(version.format, 'value') else version.format,
            data_type=version.data_type.value if hasattr(version.data_type, 'value') else version.data_type,
            created_at=version.created_at
        ) for version in versions
    ]


@model_router.post("/{model_id}/versions", response_model=ModelVersionResponse, status_code=201)
async def upload_model_version(
    model_id: int,
    version: str = Form(...),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """
    上传模型新版本
    
    Args:
        model_id: 模型ID
        version: 版本号
        file: 模型文件
        db: 数据库会话
        current_user: 当前用户
        
    Returns:
        版本信息
    """
    # 检查权限（操作员及以上可以上传模型版本）
    check_permissions(current_user, Role.OPERATOR)
    
    # 检查模型是否存在
    model = db.query(Model).filter(Model.id == model_id).first()
    if not model:
        raise HTTPException(status_code=404, detail="模型不存在")
    
    # 验证文件扩展名
    if not validate_file_extension(file.filename, ALLOWED_MODEL_EXTENSIONS):
        raise HTTPException(
            status_code=400,
            detail=f"不支持的文件格式。允许的格式: {', '.join(ALLOWED_MODEL_EXTENSIONS)}"
        )
    
    # 检查文件大小
    contents = await file.read()
    if len(contents) > MAX_MODEL_SIZE_MB * 1024 * 1024:
        raise HTTPException(
            status_code=400,
            detail=f"文件大小超过限制 ({MAX_MODEL_SIZE_MB}MB)"
        )
    
    try:
        # 检测模型格式
        model_format = model_service.detect_model_format_from_bytes(contents)
        if not model_format:
            raise HTTPException(
                status_code=400,
                detail="无法识别模型格式"
            )
        
        # 确保模型目录存在
        model_dir = os.path.join(MODEL_STORAGE_PATH, str(model_id))
        os.makedirs(model_dir, exist_ok=True)
        
        # 保存模型文件
        filename = f"{version}_{generate_unique_filename(file.filename)}"
        file_path = os.path.join(model_dir, filename)
        
        with open(file_path, "wb") as f:
            f.write(contents)
        
        # 创建版本记录
        version = ModelVersion(
            model_id=model_id,
            version=version,
            file_path=file_path,
            file_size=os.path.getsize(file_path),
            format=model_format,
            created_by=current_user.id,
            created_at=datetime.utcnow()
        )
        db.add(version)
        
        # 更新模型的最新版本
        model.latest_version_id = version.id
        
        db.commit()
        db.refresh(version)
        
        logger.info(f"模型版本上传成功: {model_id} v{version.version}")
        
        return version
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        logger.error(f"模型版本上传失败: {str(e)}")
        raise HTTPException(status_code=500, detail=f"模型版本上传失败: {str(e)}")