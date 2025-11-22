import os
import torch
import onnx
import json
import subprocess
import numpy as np
from typing import Dict, List, Any, Optional, Tuple
from pathlib import Path
from fastapi import UploadFile
import logging

logger = logging.getLogger(__name__)


class ModelFormatError(Exception):
    """模型格式错误异常"""
    pass


class ModelParserError(Exception):
    """模型解析错误异常"""
    pass


class ModelConverterError(Exception):
    """模型转换错误异常"""
    pass


class ModelUtils:
    """模型管理工具类"""
    
    # 支持的模型文件扩展名映射
    MODEL_EXTENSIONS = {
        ".pt": "pytorch",
        ".pth": "pytorch",
        ".onnx": "onnx",
        ".trt": "tensorrt",
        ".plan": "tensorrt"
    }
    
    @classmethod
    def detect_model_format(cls, file_path: str) -> str:
        """
        检测模型格式
        
        Args:
            file_path: 模型文件路径
            
        Returns:
            str: 模型格式 (pytorch, onnx, tensorrt, unknown)
        """
        file_ext = os.path.splitext(file_path)[1].lower()
        return cls.MODEL_EXTENSIONS.get(file_ext, "unknown")
    
    @classmethod
    def parse_pytorch_model(cls, file_path: str) -> Dict[str, Any]:
        """
        解析PyTorch模型
        
        Args:
            file_path: 模型文件路径
            
        Returns:
            Dict: 模型信息
        """
        try:
            # 检查是否为GPU模型，如果是则加载到CPU
            device = torch.device('cpu')
            
            # 尝试加载模型
            model = torch.load(file_path, map_location=device)
            
            # 检查是state_dict还是完整模型
            if isinstance(model, dict):
                # 这是一个state_dict
                is_state_dict = True
                # 尝试推断输入输出格式 (有限支持)
                input_shape = None
                output_shape = None
                try:
                    # 假设是常见的CNN模型，尝试创建一个简单的输入
                    dummy_input = torch.randn(1, 3, 224, 224)
                    # 这里需要知道模型结构才能进行实际推断
                    # 对于state_dict，我们只能提供有限信息
                except Exception:
                    pass
                
                return {
                    "type": "state_dict",
                    "is_state_dict": is_state_dict,
                    "input_shape": input_shape,
                    "output_shape": output_shape,
                    "keys": list(model.keys())[:20]  # 只返回前20个keys
                }
            else:
                # 这可能是一个完整模型
                is_state_dict = False
                
                # 尝试推断输入输出格式
                try:
                    # 创建一个典型的输入
                    dummy_input = torch.randn(1, 3, 224, 224)
                    
                    # 尝试前向传播
                    with torch.no_grad():
                        output = model(dummy_input)
                    
                    # 获取输出形状
                    if isinstance(output, torch.Tensor):
                        output_shape = list(output.shape)
                    elif isinstance(output, (tuple, list)):
                        output_shape = [list(o.shape) for o in output]
                    
                    return {
                        "type": type(model).__name__,
                        "is_state_dict": is_state_dict,
                        "input_shape": [1, 3, 224, 224],  # 假设的输入形状
                        "output_shape": output_shape
                    }
                except Exception as e:
                    logger.error(f"无法推断PyTorch模型输入输出: {str(e)}")
                    # 如果无法推断，返回基本信息
                    return {
                        "type": type(model).__name__,
                        "is_state_dict": is_state_dict,
                        "input_shape": None,
                        "output_shape": None
                    }
        except Exception as e:
            raise ModelParserError(f"解析PyTorch模型失败: {str(e)}")
    
    @classmethod
    def parse_onnx_model(cls, file_path: str) -> Dict[str, Any]:
        """
        解析ONNX模型
        
        Args:
            file_path: 模型文件路径
            
        Returns:
            Dict: 模型信息
        """
        try:
            # 加载ONNX模型
            model = onnx.load(file_path)
            
            # 验证模型
            onnx.checker.check_model(model)
            
            # 获取模型信息
            graph = model.graph
            
            # 获取输入信息
            inputs = []
            for input_tensor in graph.input:
                input_info = {
                    "name": input_tensor.name,
                    "shape": [],
                    "type": ""
                }
                # 尝试获取形状信息
                for dim in input_tensor.type.tensor_type.shape.dim:
                    if dim.dim_value != 0:
                        input_info["shape"].append(dim.dim_value)
                    else:
                        input_info["shape"].append("dynamic")
                
                # 获取数据类型
                input_info["type"] = onnx.TensorProto.DataType.Name(input_tensor.type.tensor_type.elem_type)
                inputs.append(input_info)
            
            # 获取输出信息
            outputs = []
            for output_tensor in graph.output:
                output_info = {
                    "name": output_tensor.name,
                    "shape": [],
                    "type": ""
                }
                # 尝试获取形状信息
                for dim in output_tensor.type.tensor_type.shape.dim:
                    if dim.dim_value != 0:
                        output_info["shape"].append(dim.dim_value)
                    else:
                        output_info["shape"].append("dynamic")
                
                # 获取数据类型
                output_info["type"] = onnx.TensorProto.DataType.Name(output_tensor.type.tensor_type.elem_type)
                outputs.append(output_info)
            
            return {
                "ir_version": model.ir_version,
                "opset_version": model.opset_import[0].version if model.opset_import else None,
                "inputs": inputs,
                "outputs": outputs,
                "input_names": [inp["name"] for inp in inputs],
                "output_names": [out["name"] for out in outputs]
            }
        except Exception as e:
            raise ModelParserError(f"解析ONNX模型失败: {str(e)}")
    
    @classmethod
    def convert_pytorch_to_onnx(cls, pt_model_path: str, onnx_output_path: str, 
                               input_shape: Tuple[int, int, int, int] = (1, 3, 224, 224),
                               input_names: List[str] = ["input"],
                               output_names: List[str] = ["output"],
                               opset_version: int = 11,
                               dynamic_axes: Optional[Dict] = None) -> bool:
        """
        将PyTorch模型转换为ONNX格式
        
        Args:
            pt_model_path: PyTorch模型路径
            onnx_output_path: ONNX输出路径
            input_shape: 输入张量形状
            input_names: 输入名称列表
            output_names: 输出名称列表
            opset_version: ONNX opset版本
            dynamic_axes: 动态维度设置
            
        Returns:
            bool: 是否转换成功
        """
        try:
            device = torch.device('cpu')
            model = torch.load(pt_model_path, map_location=device)
            
            # 创建dummy input
            dummy_input = torch.randn(*input_shape, device=device)
            
            # 处理dynamic_axes
            if dynamic_axes is None:
                dynamic_axes = {
                    'input': {0: 'batch_size'},
                    'output': {0: 'batch_size'}
                }
            
            # 导出模型
            torch.onnx.export(
                model,
                dummy_input,
                onnx_output_path,
                export_params=True,
                opset_version=opset_version,
                do_constant_folding=True,
                input_names=input_names,
                output_names=output_names,
                dynamic_axes=dynamic_axes
            )
            
            # 验证导出的模型
            onnx_model = onnx.load(onnx_output_path)
            onnx.checker.check_model(onnx_model)
            
            logger.info(f"PyTorch模型成功转换为ONNX: {onnx_output_path}")
            return True
        except Exception as e:
            logger.error(f"PyTorch转ONNX失败: {str(e)}")
            raise ModelConverterError(f"PyTorch转ONNX失败: {str(e)}")
    
    @classmethod
    def convert_onnx_to_tensorrt(cls, onnx_model_path: str, trt_output_path: str,
                                fp16: bool = False, int8: bool = False,
                                workspace_size: int = 1024,  # MB
                                max_batch_size: int = 1) -> bool:
        """
        将ONNX模型转换为TensorRT格式
        使用trtexec命令行工具
        
        Args:
            onnx_model_path: ONNX模型路径
            trt_output_path: TensorRT输出路径
            fp16: 是否使用FP16精度
            int8: 是否使用INT8精度
            workspace_size: 工作空间大小（MB）
            max_batch_size: 最大批次大小
            
        Returns:
            bool: 是否转换成功
        """
        try:
            # 构建trtexec命令
            cmd = [
                "trtexec",
                f"--onnx={onnx_model_path}",
                f"--saveEngine={trt_output_path}",
                f"--workspace={workspace_size}",
                f"--maxBatch={max_batch_size}"
            ]
            
            # 添加精度选项
            if fp16:
                cmd.append("--fp16")
            if int8:
                cmd.append("--int8")
            
            # 执行命令
            process = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True
            )
            
            stdout, stderr = process.communicate()
            
            # 检查返回码
            if process.returncode != 0:
                logger.error(f"TensorRT转换失败: {stderr}")
                raise ModelConverterError(f"TensorRT转换失败: {stderr}")
            
            logger.info(f"ONNX模型成功转换为TensorRT: {trt_output_path}")
            return True
        except Exception as e:
            logger.error(f"ONNX转TensorRT失败: {str(e)}")
            raise ModelConverterError(f"ONNX转TensorRT失败: {str(e)}")
    
    @classmethod
    def get_model_info(cls, file_path: str) -> Dict[str, Any]:
        """
        获取模型的基本信息
        
        Args:
            file_path: 模型文件路径
            
        Returns:
            Dict: 模型信息字典
        """
        model_info = {
            "file_path": file_path,
            "file_size": os.path.getsize(file_path),
            "format": cls.detect_model_format(file_path)
        }
        
        # 根据格式解析模型
        if model_info["format"] == "pytorch":
            model_info.update(cls.parse_pytorch_model(file_path))
        elif model_info["format"] == "onnx":
            model_info.update(cls.parse_onnx_model(file_path))
        elif model_info["format"] == "tensorrt":
            # TensorRT模型解析相对困难，需要使用TensorRT库
            # 这里只提供基本信息
            model_info["parsed"] = False
            model_info["message"] = "TensorRT模型需要运行时解析"
        
        return model_info
    
    @classmethod
    def save_uploaded_model_file(cls, upload_file: UploadFile, save_dir: str) -> Tuple[str, str]:
        """
        保存上传的模型文件
        
        Args:
            upload_file: 上传的文件对象
            save_dir: 保存目录
            
        Returns:
            Tuple[str, str]: (保存路径, 原始文件名)
        """
        # 确保保存目录存在
        os.makedirs(save_dir, exist_ok=True)
        
        # 生成保存路径
        file_ext = os.path.splitext(upload_file.filename)[1]
        save_filename = f"model_{Path(upload_file.filename).stem}{file_ext}"
        save_path = os.path.join(save_dir, save_filename)
        
        # 保存文件
        with open(save_path, "wb") as f:
            content = upload_file.file.read()
            f.write(content)
        
        return save_path, upload_file.filename
    
    @classmethod
    def validate_model_file(cls, file_path: str) -> bool:
        """
        验证模型文件的有效性
        
        Args:
            file_path: 模型文件路径
            
        Returns:
            bool: 是否有效
        """
        try:
            format_type = cls.detect_model_format(file_path)
            
            if format_type == "pytorch":
                # 尝试加载PyTorch模型
                torch.load(file_path, map_location=torch.device('cpu'))
            elif format_type == "onnx":
                # 尝试加载并验证ONNX模型
                model = onnx.load(file_path)
                onnx.checker.check_model(model)
            elif format_type == "tensorrt":
                # TensorRT模型需要运行时验证，这里只检查文件大小
                if os.path.getsize(file_path) == 0:
                    return False
            else:
                return False
            
            return True
        except Exception:
            return False
    
    @classmethod
    def estimate_model_memory(cls, model_info: Dict[str, Any]) -> int:
        """
        估算模型内存占用
        
        Args:
            model_info: 模型信息字典
            
        Returns:
            int: 预估内存占用（MB）
        """
        # 简单估算：文件大小的3-5倍
        file_size_mb = model_info.get("file_size", 0) / (1024 * 1024)
        
        # 根据模型格式调整系数
        format_type = model_info.get("format")
        if format_type == "pytorch":
            # PyTorch模型在内存中通常需要更多空间
            multiplier = 4.0
        elif format_type == "onnx":
            multiplier = 3.0
        elif format_type == "tensorrt":
            # TensorRT模型已经优化，内存占用较小
            multiplier = 2.0
        else:
            multiplier = 3.5
        
        return int(file_size_mb * multiplier)
    
    @classmethod
    def generate_model_config(cls, model_info: Dict[str, Any]) -> Dict[str, Any]:
        """
        根据模型信息生成默认配置
        
        Args:
            model_info: 模型信息字典
            
        Returns:
            Dict: 模型配置
        """
        config = {
            "model_format": model_info.get("format"),
            "batch_size": 1,
            "precision": "fp32",
            "max_memory_mb": cls.estimate_model_memory(model_info),
            "optimization": {
                "enabled": True,
                "tensorrt_conversion": False,
                "fp16": False,
                "int8": False
            }
        }
        
        # 根据模型格式和信息调整配置
        if model_info.get("format") == "onnx":
            config["optimization"]["tensorrt_conversion"] = True
        
        # 设置默认输入形状
        if "input_shape" in model_info and model_info["input_shape"]:
            config["input_shape"] = model_info["input_shape"]
        
        return config