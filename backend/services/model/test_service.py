import os
import time
import json
import cv2
import numpy as np
import torch
import logging
from typing import Dict, List, Any, Optional, Tuple
from pathlib import Path
from PIL import Image

from utils.model_utils import ModelUtils

logger = logging.getLogger(__name__)


class ModelTestService:
    """模型测试服务类"""
    
    def __init__(self, models_dir: str, test_data_dir: str):
        """
        初始化模型测试服务
        
        Args:
            models_dir: 模型存储目录
            test_data_dir: 测试数据目录
        """
        self.models_dir = models_dir
        self.test_data_dir = test_data_dir
        os.makedirs(test_data_dir, exist_ok=True)
        
        # 创建测试数据子目录
        self.test_images_dir = os.path.join(test_data_dir, "images")
        self.test_videos_dir = os.path.join(test_data_dir, "videos")
        self.test_results_dir = os.path.join(test_data_dir, "results")
        
        for dir_path in [self.test_images_dir, self.test_videos_dir, self.test_results_dir]:
            os.makedirs(dir_path, exist_ok=True)
    
    def preprocess_image(self, image_path: str, input_shape: Tuple[int, int, int, int] = None,
                        normalize: bool = True,
                        to_tensor: bool = True,
                        resize: bool = True) -> Any:
        """
        预处理测试图像
        
        Args:
            image_path: 图像路径
            input_shape: 输入形状 [batch, channels, height, width]
            normalize: 是否标准化
            to_tensor: 是否转换为PyTorch张量
            resize: 是否调整大小
            
        Returns:
            预处理后的图像数据
        """
        try:
            # 读取图像
            img = cv2.imread(image_path)
            if img is None:
                raise FileNotFoundError(f"无法读取图像: {image_path}")
            
            # 转换为RGB
            img = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
            
            original_h, original_w = img.shape[:2]
            
            # 调整大小
            if resize and input_shape:
                target_h, target_w = input_shape[2], input_shape[3]
                img = cv2.resize(img, (target_w, target_h))
            
            # 转换为float32
            img = img.astype(np.float32)
            
            # 标准化
            if normalize:
                # ImageNet标准化
                img /= 255.0
                mean = [0.485, 0.456, 0.406]
                std = [0.229, 0.224, 0.225]
                img = (img - mean) / std
            
            # 调整通道顺序 (HWC -> CHW)
            img = np.transpose(img, (2, 0, 1))
            
            # 添加batch维度
            img = np.expand_dims(img, axis=0)
            
            # 转换为PyTorch张量
            if to_tensor:
                img = torch.from_numpy(img)
            
            return {
                "data": img,
                "original_size": (original_h, original_w),
                "processed_size": (img.shape[2], img.shape[3]) if isinstance(img, torch.Tensor) else (img.shape[2], img.shape[3])
            }
        except Exception as e:
            logger.error(f"图像预处理失败: {str(e)}")
            raise
    
    def run_pytorch_model_test(self, model_path: str, test_image_path: str,
                             input_shape: Optional[Tuple[int, int, int, int]] = None) -> Dict[str, Any]:
        """
        测试PyTorch模型
        
        Args:
            model_path: 模型路径
            test_image_path: 测试图像路径
            input_shape: 输入形状
            
        Returns:
            Dict: 测试结果
        """
        results = {
            "model_path": model_path,
            "test_image": test_image_path,
            "format": "pytorch",
            "output": None,
            "inference_time_ms": 0,
            "success": False
        }
        
        try:
            # 加载模型
            device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
            model = torch.load(model_path, map_location=device)
            model.eval()
            
            # 预处理图像
            preprocessed = self.preprocess_image(test_image_path, input_shape)
            image_data = preprocessed["data"].to(device)
            
            # 执行推理
            with torch.no_grad():
                start_time = time.time()
                output = model(image_data)
                end_time = time.time()
            
            # 计算推理时间
            inference_time = (end_time - start_time) * 1000  # 毫秒
            
            # 转换输出格式
            if isinstance(output, torch.Tensor):
                output_data = output.cpu().numpy().tolist()
            elif isinstance(output, (list, tuple)):
                output_data = [o.cpu().numpy().tolist() if isinstance(o, torch.Tensor) else o for o in output]
            else:
                output_data = output
            
            results["output"] = output_data
            results["inference_time_ms"] = inference_time
            results["device"] = str(device)
            results["success"] = True
            
            # 获取基本统计信息
            if isinstance(output, torch.Tensor):
                results["output_shape"] = list(output.shape)
                results["output_type"] = str(output.dtype)
            
            logger.info(f"PyTorch模型测试成功，推理时间: {inference_time:.2f}ms")
        except Exception as e:
            logger.error(f"PyTorch模型测试失败: {str(e)}")
            results["error"] = str(e)
        
        return results
    
    def run_onnx_model_test(self, model_path: str, test_image_path: str,
                           input_shape: Optional[Tuple[int, int, int, int]] = None) -> Dict[str, Any]:
        """
        测试ONNX模型
        
        Args:
            model_path: 模型路径
            test_image_path: 测试图像路径
            input_shape: 输入形状
            
        Returns:
            Dict: 测试结果
        """
        results = {
            "model_path": model_path,
            "test_image": test_image_path,
            "format": "onnx",
            "output": None,
            "inference_time_ms": 0,
            "success": False
        }
        
        try:
            import onnxruntime as rt
            
            # 创建推理会话
            sess = rt.InferenceSession(model_path)
            
            # 获取输入信息
            input_name = sess.get_inputs()[0].name
            input_shape = sess.get_inputs()[0].shape if input_shape is None else input_shape
            
            # 预处理图像 - 注意ONNX使用numpy数组
            preprocessed = self.preprocess_image(test_image_path, input_shape, to_tensor=False)
            image_data = preprocessed["data"]
            
            # 执行推理
            start_time = time.time()
            output = sess.run(None, {input_name: image_data})
            end_time = time.time()
            
            # 计算推理时间
            inference_time = (end_time - start_time) * 1000  # 毫秒
            
            # 转换输出格式
            output_data = [o.tolist() for o in output]
            
            results["output"] = output_data
            results["inference_time_ms"] = inference_time
            results["success"] = True
            
            # 获取基本统计信息
            results["output_shape"] = [list(o.shape) for o in output]
            
            logger.info(f"ONNX模型测试成功，推理时间: {inference_time:.2f}ms")
        except ImportError:
            error_msg = "onnxruntime未安装，无法测试ONNX模型"
            logger.warning(error_msg)
            results["error"] = error_msg
        except Exception as e:
            logger.error(f"ONNX模型测试失败: {str(e)}")
            results["error"] = str(e)
        
        return results
    
    def run_model_test(self, model_path: str, test_image_path: str,
                      input_shape: Optional[Tuple[int, int, int, int]] = None) -> Dict[str, Any]:
        """
        运行模型测试（根据模型格式自动选择测试方法）
        
        Args:
            model_path: 模型路径
            test_image_path: 测试图像路径
            input_shape: 输入形状
            
        Returns:
            Dict: 测试结果
        """
        # 检测模型格式
        model_format = ModelUtils.detect_model_format(model_path)
        
        # 根据格式选择测试方法
        if model_format == "pytorch":
            return self.run_pytorch_model_test(model_path, test_image_path, input_shape)
        elif model_format == "onnx":
            return self.run_onnx_model_test(model_path, test_image_path, input_shape)
        else:
            logger.error(f"不支持的模型格式: {model_format}")
            return {
                "model_path": model_path,
                "test_image": test_image_path,
                "format": model_format,
                "success": False,
                "error": f"不支持的模型格式: {model_format}"
            }
    
    def visualize_results(self, test_results: Dict[str, Any], output_path: Optional[str] = None) -> str:
        """
        可视化测试结果
        
        Args:
            test_results: 测试结果
            output_path: 输出图像路径
            
        Returns:
            str: 输出图像路径
        """
        try:
            # 读取原始图像
            image_path = test_results.get("test_image")
            if not image_path or not os.path.exists(image_path):
                raise FileNotFoundError(f"测试图像不存在: {image_path}")
            
            img = cv2.imread(image_path)
            
            # 根据任务类型可视化不同结果
            model_info = ModelUtils.get_model_info(test_results["model_path"])
            
            # 这里根据不同的任务类型（分类、检测、分割等）实现不同的可视化逻辑
            # 简化示例：添加推理时间文本
            inference_time = test_results.get("inference_time_ms", 0)
            cv2.putText(img, f"Inference: {inference_time:.2f}ms", (10, 30),
                        cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 2)
            
            # 根据模型格式添加标签
            model_format = test_results.get("format", "unknown")
            cv2.putText(img, f"Format: {model_format}", (10, 60),
                        cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 2)
            
            # 输出路径
            if output_path is None:
                model_name = Path(test_results["model_path"]).stem
                image_name = Path(image_path).stem
                output_path = os.path.join(self.test_results_dir, f"{model_name}_result_{image_name}.jpg")
            
            # 保存结果图像
            cv2.imwrite(output_path, img)
            
            return output_path
        except Exception as e:
            logger.error(f"结果可视化失败: {str(e)}")
            raise
    
    def evaluate_model(self, model_path: str, dataset_path: str,
                      batch_size: int = 1,
                      metrics: List[str] = None) -> Dict[str, Any]:
        """
        评估模型性能
        
        Args:
            model_path: 模型路径
            dataset_path: 评估数据集路径
            batch_size: 批次大小
            metrics: 要计算的指标列表
            
        Returns:
            Dict: 评估结果
        """
        if metrics is None:
            metrics = ["accuracy", "precision", "recall", "f1"]
        
        results = {
            "model_path": model_path,
            "dataset_path": dataset_path,
            "batch_size": batch_size,
            "metrics": {},
            "per_class_metrics": {},
            "inference_times": [],
            "success": False
        }
        
        try:
            # 获取数据集中的图像
            image_extensions = ['.jpg', '.jpeg', '.png', '.bmp']
            image_files = [f for f in os.listdir(dataset_path) 
                          if os.path.isfile(os.path.join(dataset_path, f)) 
                          and Path(f).suffix.lower() in image_extensions]
            
            if not image_files:
                raise ValueError(f"数据集中没有图像文件: {dataset_path}")
            
            logger.info(f"开始评估，共 {len(image_files)} 张图像")
            
            # 检测模型格式
            model_format = ModelUtils.detect_model_format(model_path)
            results["model_format"] = model_format
            
            # 运行批量测试
            for i, img_file in enumerate(image_files):
                img_path = os.path.join(dataset_path, img_file)
                
                # 运行测试
                test_result = self.run_model_test(model_path, img_path)
                
                if test_result["success"]:
                    results["inference_times"].append(test_result["inference_time_ms"])
                
                # 这里应该根据任务类型计算各种指标
                # 简化示例：只记录推理时间统计
                
                # 进度显示
                if (i + 1) % 10 == 0:
                    logger.info(f"已评估 {i + 1}/{len(image_files)} 张图像")
            
            # 计算统计指标
            if results["inference_times"]:
                results["metrics"]["avg_inference_time"] = sum(results["inference_times"]) / len(results["inference_times"])
                results["metrics"]["min_inference_time"] = min(results["inference_times"])
                results["metrics"]["max_inference_time"] = max(results["inference_times"])
                results["metrics"]["total_images"] = len(image_files)
                results["metrics"]["successful_tests"] = len(results["inference_times"])
            
            results["success"] = True
            logger.info(f"模型评估完成")
        except Exception as e:
            logger.error(f"模型评估失败: {str(e)}")
            results["error"] = str(e)
        
        return results
    
    def validate_model_compatibility(self, model_path: str, target_platform: str) -> Dict[str, Any]:
        """
        验证模型与目标平台的兼容性
        
        Args:
            model_path: 模型路径
            target_platform: 目标平台 (cuda, cpu, jetson, mobile)
            
        Returns:
            Dict: 兼容性验证结果
        """
        results = {
            "model_path": model_path,
            "target_platform": target_platform,
            "compatible": False,
            "recommendations": [],
            "warnings": []
        }
        
        try:
            # 获取模型信息
            model_info = ModelUtils.get_model_info(model_path)
            model_format = model_info.get("format")
            model_size_mb = model_info.get("file_size", 0) / (1024 * 1024)
            
            results["model_format"] = model_format
            results["model_size_mb"] = model_size_mb
            
            # 基本兼容性检查
            compatible = True
            
            if target_platform == "cuda":
                # CUDA平台检查
                if model_format not in ["pytorch", "onnx", "tensorrt"]:
                    compatible = False
                    results["warnings"].append(f"CUDA平台推荐使用PyTorch/ONNX/TensorRT格式，当前格式: {model_format}")
                
                # 如果是TensorRT，直接兼容
                if model_format == "tensorrt":
                    results["recommendations"].append("TensorRT格式在CUDA平台上性能最佳")
                else:
                    results["recommendations"].append("建议转换为TensorRT格式以获得最佳性能")
                    
            elif target_platform == "cpu":
                # CPU平台检查
                if model_format not in ["onnx", "pytorch"]:
                    results["warnings"].append(f"CPU平台推荐使用ONNX格式，当前格式: {model_format}")
                
                results["recommendations"].append("建议使用ONNX格式以获得更好的CPU性能")
                results["recommendations"].append("考虑模型量化以减少内存占用")
                
            elif target_platform == "jetson":
                # Jetson平台检查
                if model_format != "tensorrt":
                    compatible = False
                    results["warnings"].append("Jetson平台强烈建议使用TensorRT格式以获得最佳性能")
                
                # 内存限制检查
                if model_size_mb > 200:
                    results["warnings"].append(f"模型大小 {model_size_mb:.2f}MB 可能超过Jetson设备内存限制")
                    results["recommendations"].append("考虑使用FP16/INT8精度和模型剪枝")
                
            elif target_platform == "mobile":
                # 移动平台检查
                compatible = False
                results["warnings"].append(f"移动平台需要特殊优化，当前格式 {model_format} 不直接兼容")
                results["recommendations"].append("建议转换为TensorFlow Lite或ONNX Mobile格式")
                results["recommendations"].append("必须进行INT8量化和模型剪枝")
                
                # 严格的大小限制
                if model_size_mb > 50:
                    results["warnings"].append(f"模型大小 {model_size_mb:.2f}MB 超过移动设备推荐限制")
            
            results["compatible"] = compatible
            
            # 通用建议
            if model_size_mb > 500:
                results["recommendations"].append("模型较大，考虑模型压缩和优化")
            
            logger.info(f"模型兼容性验证完成，兼容: {compatible}")
        except Exception as e:
            logger.error(f"模型兼容性验证失败: {str(e)}")
            results["error"] = str(e)
        
        return results
    
    def save_test_results(self, test_results: Dict[str, Any], output_dir: Optional[str] = None) -> str:
        """
        保存测试结果到文件
        
        Args:
            test_results: 测试结果
            output_dir: 输出目录
            
        Returns:
            str: 输出文件路径
        """
        try:
            if output_dir is None:
                output_dir = self.test_results_dir
            
            # 生成文件名
            model_name = Path(test_results["model_path"]).stem
            timestamp = time.strftime("%Y%m%d_%H%M%S")
            output_path = os.path.join(output_dir, f"{model_name}_test_results_{timestamp}.json")
            
            # 保存为JSON
            with open(output_path, 'w', encoding='utf-8') as f:
                json.dump(test_results, f, indent=2, ensure_ascii=False, default=str)
            
            logger.info(f"测试结果已保存到: {output_path}")
            return output_path
        except Exception as e:
            logger.error(f"保存测试结果失败: {str(e)}")
            raise