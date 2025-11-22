import os
import json
import time
import torch
import onnx
import cv2
import numpy as np
from typing import List, Optional, Dict, Any
from fastapi import UploadFile
from sqlalchemy.orm import Session

from config.config import settings
from models.model import Model, ModelVersion, ModelStatus, ModelFormat, DataType, TaskType


class ModelService:
    """模型服务类，处理模型相关的业务逻辑"""
    
    def __init__(self):
        # 确保存储目录存在
        self.model_storage_path = os.path.join(
            settings.LOCAL_STORAGE_PATH, 
            settings.MODEL_STORAGE_PATH
        )
        os.makedirs(self.model_storage_path, exist_ok=True)
        
    def _detect_model_format(self, file_extension: str) -> ModelFormat:
        """根据文件扩展名检测模型格式"""
        if file_extension.lower() in ['.pt', '.pth']:
            return ModelFormat.PYTORCH
        elif file_extension.lower() == '.onnx':
            return ModelFormat.ONNX
        elif file_extension.lower() in ['.trt', '.plan']:
            return ModelFormat.TENSORRT
        else:
            raise ValueError(f"Unsupported model format: {file_extension}")
    
    def _extract_model_info(self, file_path: str, model_format: ModelFormat) -> Dict[str, Any]:
        """提取模型信息"""
        info = {}
        
        try:
            if model_format == ModelFormat.PYTORCH:
                # 加载PyTorch模型
                model = torch.jit.load(file_path) if '.pt' in file_path else torch.load(file_path)
                # 尝试获取模型信息（这里是简化实现，实际可能需要更多逻辑）
                info['input_shape'] = json.dumps([[1, 3, 224, 224]])  # 默认形状
                info['output_shape'] = json.dumps([[1, 1000]])  # 默认形状
                
            elif model_format == ModelFormat.ONNX:
                # 加载ONNX模型
                model = onnx.load(file_path)
                # 获取输入输出信息
                input_tensors = [node.name for node in model.graph.input]
                output_tensors = [node.name for node in model.graph.output]
                
                # 获取输入形状
                input_shapes = []
                for node in model.graph.input:
                    dims = [dim.dim_value for dim in node.type.tensor_type.shape.dim]
                    input_shapes.append(dims)
                
                info['input_shape'] = json.dumps(input_shapes)
                info['output_shape'] = json.dumps(output_tensors)
        
        except Exception as e:
            print(f"Error extracting model info: {e}")
            # 如果提取失败，使用默认值
            info['input_shape'] = json.dumps([[1, 3, 224, 224]])
            info['output_shape'] = json.dumps([[1, 1000]])
        
        return info
    
    async def upload_model(
        self,
        db: Session,
        file: UploadFile,
        name: str,
        description: Optional[str],
        task_type: TaskType,
        creator_id: int
    ) -> Model:
        """上传模型文件"""
        # 获取文件扩展名
        file_extension = os.path.splitext(file.filename)[1]
        
        # 检测模型格式
        model_format = self._detect_model_format(file_extension)
        
        # 生成唯一文件名
        timestamp = int(time.time())
        file_name = f"{name.replace(' ', '_')}_{timestamp}{file_extension}"
        file_path = os.path.join(self.model_storage_path, file_name)
        
        # 保存文件
        with open(file_path, "wb") as buffer:
            content = await file.read()
            buffer.write(content)
        
        # 提取模型信息
        model_info = self._extract_model_info(file_path, model_format)
        
        # 检查是否已有同名模型
        existing_model = db.query(Model).filter(Model.name == name).first()
        version = 1
        if existing_model:
            # 创建新版本
            version = existing_model.version + 1
            
            # 创建模型版本记录
            model_version = ModelVersion(
                model_id=existing_model.id,
                version=version,
                file_path=file_path,
                format=model_format,
                data_type=DataType.FP32
            )
            db.add(model_version)
            
            # 更新主模型记录
            existing_model.version = version
            existing_model.file_path = file_path
            existing_model.format = model_format
            existing_model.input_shape = model_info['input_shape']
            existing_model.output_shape = model_info['output_shape']
            existing_model.status = ModelStatus.DRAFT
            
            db.commit()
            db.refresh(existing_model)
            return existing_model
        else:
            # 创建新模型
            new_model = Model(
                name=name,
                description=description,
                format=model_format,
                status=ModelStatus.DRAFT,
                file_path=file_path,
                data_type=DataType.FP32,
                task_type=task_type,
                input_shape=model_info['input_shape'],
                output_shape=model_info['output_shape'],
                version=version,
                is_default=True,
                creator_id=creator_id
            )
            
            db.add(new_model)
            db.commit()
            db.refresh(new_model)
            
            return new_model
    
    def test_model(
        self,
        model: Model,
        image_paths: List[str],
        test_type: str = "accuracy"
    ) -> Dict[str, Any]:
        """测试模型性能和准确性"""
        results = []
        inference_times = []
        
        # 加载模型
        try:
            if model.format == ModelFormat.PYTORCH:
                # 这里是简化实现，实际需要根据模型类型进行适当的推理
                print(f"Loading PyTorch model: {model.file_path}")
                
            elif model.format == ModelFormat.ONNX:
                print(f"Loading ONNX model: {model.file_path}")
                
            elif model.format == ModelFormat.TENSORRT:
                print(f"Loading TensorRT model: {model.file_path}")
        
        except Exception as e:
            raise ValueError(f"Failed to load model: {str(e)}")
        
        # 测试每张图片
        for image_path in image_paths:
            if not os.path.exists(image_path):
                results.append({
                    "image_path": image_path,
                    "status": "error",
                    "message": "Image not found"
                })
                continue
            
            try:
                # 读取图片
                image = cv2.imread(image_path)
                if image is None:
                    raise ValueError("Failed to read image")
                
                # 预处理图片
                image = cv2.resize(image, (224, 224))
                image = image.astype(np.float32) / 255.0
                image = np.transpose(image, (2, 0, 1))
                image = np.expand_dims(image, axis=0)
                
                # 模拟推理（这里是简化实现）
                start_time = time.time()
                # 实际项目中应该在这里调用模型进行推理
                time.sleep(0.05)  # 模拟推理时间
                inference_time = (time.time() - start_time) * 1000  # 转换为毫秒
                inference_times.append(inference_time)
                
                # 模拟结果
                result = {
                    "image_path": image_path,
                    "status": "success",
                    "inference_time_ms": inference_time,
                    "predictions": [
                        {"class": "person", "confidence": 0.95, "bbox": [10, 20, 100, 200]},
                        {"class": "car", "confidence": 0.88, "bbox": [150, 30, 250, 150]}
                    ]
                }
                results.append(result)
                
            except Exception as e:
                results.append({
                    "image_path": image_path,
                    "status": "error",
                    "message": str(e)
                })
        
        # 计算平均推理时间
        avg_inference_time = sum(inference_times) / len(inference_times) if inference_times else 0
        
        return {
            "model_id": model.id,
            "test_type": test_type,
            "results": results,
            "average_inference_time_ms": avg_inference_time,
            "accuracy": 0.92  # 模拟准确率
        }
    
    def optimize_model(
        self,
        db: Session,
        model: Model,
        data_type: DataType
    ) -> Model:
        """优化模型（转换为TensorRT）"""
        if model.format == ModelFormat.TENSORRT:
            raise ValueError("Model is already in TensorRT format")
        
        try:
            # 生成优化后的文件名
            timestamp = int(time.time())
            optimized_file_name = f"{os.path.splitext(os.path.basename(model.file_path))[0]}_trt_{timestamp}.trt"
            optimized_file_path = os.path.join(self.model_storage_path, optimized_file_name)
            
            # 这里是简化实现，实际需要调用TensorRT进行模型转换和优化
            # 例如：使用trtexec工具或TensorRT Python API进行转换
            print(f"Optimizing model to TensorRT format: {optimized_file_path}")
            print(f"Target data type: {data_type.value}")
            
            # 模拟优化过程
            time.sleep(2)
            
            # 创建空文件作为示例
            with open(optimized_file_path, 'w') as f:
                f.write("This is a placeholder for TensorRT model file")
            
            # 更新模型信息
            model.original_file_path = model.file_path  # 保存原始文件路径
            model.file_path = optimized_file_path
            model.format = ModelFormat.TENSORRT
            model.data_type = data_type
            model.status = ModelStatus.TESTING
            
            # 创建新版本记录
            model_version = ModelVersion(
                model_id=model.id,
                version=model.version + 1,
                file_path=optimized_file_path,
                format=ModelFormat.TENSORRT,
                data_type=data_type
            )
            db.add(model_version)
            
            model.version += 1
            
            db.commit()
            db.refresh(model)
            
            return model
            
        except Exception as e:
            raise ValueError(f"Failed to optimize model: {str(e)}")