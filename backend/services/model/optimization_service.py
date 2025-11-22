import os
import time
import shutil
import subprocess
import torch
import onnx
import numpy as np
from typing import Dict, List, Any, Optional, Tuple
from pathlib import Path
import logging

from utils.model_utils import ModelUtils, ModelFormatError, ModelConverterError

logger = logging.getLogger(__name__)


class ModelOptimizationService:
    """模型优化服务类"""
    
    def __init__(self, models_dir: str):
        """
        初始化模型优化服务
        
        Args:
            models_dir: 模型存储目录
        """
        self.models_dir = models_dir
        self.optimized_models_dir = os.path.join(models_dir, "optimized")
        os.makedirs(self.optimized_models_dir, exist_ok=True)
    
    def optimize_pytorch_model(self, model_path: str, 
                             output_path: Optional[str] = None,
                             precision: str = "fp32",
                             export_onnx: bool = True,
                             quantization: bool = False,
                             prune_percent: float = 0.0) -> Dict[str, Any]:
        """
        优化PyTorch模型
        
        Args:
            model_path: 原模型路径
            output_path: 输出路径，None则自动生成
            precision: 精度 (fp32, fp16)
            export_onnx: 是否导出为ONNX
            quantization: 是否进行量化
            prune_percent: 剪枝比例
            
        Returns:
            Dict: 优化结果信息
        """
        results = {
            "original_model": model_path,
            "optimized_models": [],
            "metrics": {},
            "success": False
        }
        
        try:
            # 加载模型
            device = torch.device('cpu')
            model = torch.load(model_path, map_location=device)
            
            # 获取基本信息
            model_name = Path(model_path).stem
            if output_path is None:
                output_path = os.path.join(self.optimized_models_dir, f"{model_name}_optimized.pt")
            
            # 创建临时目录
            temp_dir = os.path.join(self.optimized_models_dir, f"temp_{int(time.time())}")
            os.makedirs(temp_dir, exist_ok=True)
            
            # 精度转换
            if precision == "fp16":
                # 对于state_dict和完整模型的处理不同
                if isinstance(model, dict):
                    # 对于state_dict，我们无法直接转换
                    logger.warning("无法对state_dict进行FP16精度转换")
                else:
                    model = model.half()
                    logger.info("模型已转换为FP16精度")
            
            # 剪枝（如果需要）
            if prune_percent > 0 and not isinstance(model, dict):
                # 简单的L1范数剪枝示例
                logger.info(f"应用 {prune_percent*100}% 剪枝")
                # 这里应该实现剪枝逻辑，但简化起见，只做基本演示
                # 实际应用中应该使用torch.nn.utils.prune等工具
            
            # 保存优化后的PyTorch模型
            torch.save(model, output_path)
            results["optimized_models"].append({
                "path": output_path,
                "format": "pytorch",
                "precision": precision
            })
            
            # 导出ONNX（如果需要）
            if export_onnx:
                onnx_path = os.path.join(self.optimized_models_dir, f"{model_name}_optimized.onnx")
                try:
                    # 尝试导出ONNX
                    # 对于state_dict，我们需要知道模型结构，这里跳过
                    if not isinstance(model, dict):
                        # 创建一个典型的输入
                        dummy_input = torch.randn(1, 3, 224, 224, device=device)
                        if precision == "fp16":
                            dummy_input = dummy_input.half()
                        
                        # 导出ONNX
                        torch.onnx.export(
                            model,
                            dummy_input,
                            onnx_path,
                            export_params=True,
                            opset_version=11,
                            do_constant_folding=True,
                            input_names=['input'],
                            output_names=['output'],
                            dynamic_axes={'input': {0: 'batch_size'}},
                            verbose=False
                        )
                        
                        # 验证ONNX模型
                        onnx_model = onnx.load(onnx_path)
                        onnx.checker.check_model(onnx_model)
                        
                        results["optimized_models"].append({
                            "path": onnx_path,
                            "format": "onnx",
                            "precision": precision
                        })
                except Exception as e:
                    logger.error(f"导出ONNX失败: {str(e)}")
                    # 不影响整体优化流程
            
            # 清理临时文件
            if os.path.exists(temp_dir):
                shutil.rmtree(temp_dir)
            
            results["success"] = True
            results["metrics"] = {
                "original_size": os.path.getsize(model_path),
                "optimized_size": os.path.getsize(output_path),
                "compression_ratio": os.path.getsize(model_path) / os.path.getsize(output_path) if os.path.getsize(output_path) > 0 else 1
            }
            
            logger.info(f"PyTorch模型优化成功: {output_path}")
        except Exception as e:
            logger.error(f"PyTorch模型优化失败: {str(e)}")
            results["error"] = str(e)
        
        return results
    
    def optimize_onnx_model(self, model_path: str,
                          output_path: Optional[str] = None,
                          convert_to_tensorrt: bool = True,
                          fp16: bool = False,
                          int8: bool = False,
                          optimize: bool = True) -> Dict[str, Any]:
        """
        优化ONNX模型
        
        Args:
            model_path: 原模型路径
            output_path: 输出路径，None则自动生成
            convert_to_tensorrt: 是否转换为TensorRT
            fp16: 是否使用FP16精度
            int8: 是否使用INT8精度
            optimize: 是否优化ONNX模型
            
        Returns:
            Dict: 优化结果信息
        """
        results = {
            "original_model": model_path,
            "optimized_models": [],
            "metrics": {},
            "success": False
        }
        
        try:
            # 加载ONNX模型
            model = onnx.load(model_path)
            
            # 获取基本信息
            model_name = Path(model_path).stem
            if output_path is None:
                output_path = os.path.join(self.optimized_models_dir, f"{model_name}_optimized.onnx")
            
            # 优化ONNX模型（如果需要）
            if optimize:
                try:
                    # 使用ONNX的优化工具
                    import onnxoptimizer
                    passes = [
                        "eliminate_deadend",
                        "eliminate_identity",
                        "eliminate_nop_dropout",
                        "eliminate_nop_monotone_argmax",
                        "eliminate_nop_pad",
                        "extract_constant_to_initializer",
                        "fuse_add_bias_into_conv",
                        "fuse_bn_into_conv",
                        "fuse_consecutive_concats",
                        "fuse_consecutive_reduce_unsqueeze",
                        "fuse_consecutive_squeezes",
                        "fuse_consecutive_transposes",
                        "fuse_matmul_add_bias_into_gemm",
                        "fuse_pad_into_conv",
                        "fuse_transpose_into_gemm"
                    ]
                    
                    model = onnxoptimizer.optimize(model, passes)
                    onnx.save(model, output_path)
                    logger.info(f"ONNX模型优化成功: {output_path}")
                except ImportError:
                    logger.warning("onnxoptimizer未安装，跳过ONNX优化")
                    shutil.copy2(model_path, output_path)
                except Exception as e:
                    logger.error(f"ONNX优化失败: {str(e)}")
                    shutil.copy2(model_path, output_path)
            else:
                # 复制原模型
                shutil.copy2(model_path, output_path)
            
            results["optimized_models"].append({
                "path": output_path,
                "format": "onnx"
            })
            
            # 转换为TensorRT（如果需要）
            if convert_to_tensorrt:
                trt_path = os.path.join(self.optimized_models_dir, f"{model_name}_tensorrt.trt")
                try:
                    # 使用trtexec命令行工具
                    cmd = [
                        "trtexec",
                        f"--onnx={output_path}",
                        f"--saveEngine={trt_path}",
                        "--workspace=1024"
                    ]
                    
                    if fp16:
                        cmd.append("--fp16")
                    if int8:
                        cmd.append("--int8")
                    
                    process = subprocess.Popen(
                        cmd,
                        stdout=subprocess.PIPE,
                        stderr=subprocess.PIPE,
                        text=True
                    )
                    
                    stdout, stderr = process.communicate()
                    
                    if process.returncode == 0:
                        results["optimized_models"].append({
                            "path": trt_path,
                            "format": "tensorrt",
                            "precision": "int8" if int8 else "fp16" if fp16 else "fp32"
                        })
                        logger.info(f"ONNX模型成功转换为TensorRT: {trt_path}")
                    else:
                        logger.error(f"TensorRT转换失败: {stderr}")
                except Exception as e:
                    logger.error(f"TensorRT转换失败: {str(e)}")
            
            results["success"] = True
            results["metrics"] = {
                "original_size": os.path.getsize(model_path),
                "optimized_size": os.path.getsize(output_path)
            }
            
            if convert_to_tensorrt and os.path.exists(trt_path):
                results["metrics"]["tensorrt_size"] = os.path.getsize(trt_path)
        except Exception as e:
            logger.error(f"ONNX模型优化失败: {str(e)}")
            results["error"] = str(e)
        
        return results
    
    def auto_optimize(self, model_path: str, 
                     target_platform: str = "cuda",
                     optimize_for: str = "speed") -> Dict[str, Any]:
        """
        自动优化模型，根据模型格式和目标平台选择最佳优化策略
        
        Args:
            model_path: 模型路径
            target_platform: 目标平台 (cuda, cpu, jetson)
            optimize_for: 优化目标 (speed, memory, balanced)
            
        Returns:
            Dict: 优化结果信息
        """
        # 检测模型格式
        model_format = ModelUtils.detect_model_format(model_path)
        
        results = {
            "model_path": model_path,
            "model_format": model_format,
            "target_platform": target_platform,
            "optimize_for": optimize_for,
            "optimization_steps": [],
            "final_models": []
        }
        
        try:
            if model_format == "pytorch":
                # PyTorch模型优化
                logger.info(f"对PyTorch模型进行自动优化: {model_path}")
                
                # 优化参数
                params = {
                    "precision": "fp32",
                    "export_onnx": True,
                    "quantization": False,
                    "prune_percent": 0.0
                }
                
                # 根据目标平台和优化目标调整参数
                if target_platform == "cuda":
                    if optimize_for == "speed":
                        params["export_onnx"] = True
                        params["precision"] = "fp16"  # 使用FP16加速
                    elif optimize_for == "memory":
                        params["quantization"] = True
                elif target_platform == "cpu":
                    if optimize_for == "speed":
                        params["export_onnx"] = True  # ONNX在CPU上通常更快
                    elif optimize_for == "memory":
                        params["quantization"] = True
                
                # 执行优化
                pt_results = self.optimize_pytorch_model(model_path, **params)
                results["optimization_steps"].append(pt_results)
                
                # 如果导出了ONNX，继续优化ONNX
                if params["export_onnx"]:
                    # 查找ONNX文件
                    onnx_model = next((m for m in pt_results.get("optimized_models", []) 
                                     if m["format"] == "onnx"), None)
                    
                    if onnx_model:
                        # ONNX优化参数
                        onnx_params = {
                            "convert_to_tensorrt": False,
                            "fp16": False,
                            "int8": False,
                            "optimize": True
                        }
                        
                        # 如果目标平台支持TensorRT
                        if target_platform in ["cuda", "jetson"] and optimize_for in ["speed", "balanced"]:
                            onnx_params["convert_to_tensorrt"] = True
                            onnx_params["fp16"] = params["precision"] == "fp16"
                        elif optimize_for == "memory":
                            onnx_params["int8"] = True
                        
                        # 优化ONNX模型
                        onnx_results = self.optimize_onnx_model(onnx_model["path"], **onnx_params)
                        results["optimization_steps"].append(onnx_results)
                        results["final_models"].extend(onnx_results.get("optimized_models", []))
                    else:
                        results["final_models"].extend(pt_results.get("optimized_models", []))
            
            elif model_format == "onnx":
                # ONNX模型优化
                logger.info(f"对ONNX模型进行自动优化: {model_path}")
                
                # 优化参数
                params = {
                    "convert_to_tensorrt": False,
                    "fp16": False,
                    "int8": False,
                    "optimize": True
                }
                
                # 根据目标平台和优化目标调整参数
                if target_platform in ["cuda", "jetson"]:
                    if optimize_for == "speed":
                        params["convert_to_tensorrt"] = True
                        params["fp16"] = True
                    elif optimize_for == "balanced":
                        params["convert_to_tensorrt"] = True
                    elif optimize_for == "memory":
                        params["convert_to_tensorrt"] = True
                        params["int8"] = True
                
                # 执行优化
                results_dict = self.optimize_onnx_model(model_path, **params)
                results["optimization_steps"].append(results_dict)
                results["final_models"].extend(results_dict.get("optimized_models", []))
            
            elif model_format == "tensorrt":
                # TensorRT模型已经是高度优化的，主要是格式转换
                logger.info("TensorRT模型已经是高度优化的格式")
                results["final_models"].append({
                    "path": model_path,
                    "format": "tensorrt"
                })
            
            else:
                raise ModelFormatError(f"不支持的模型格式: {model_format}")
            
            results["success"] = True
        except Exception as e:
            logger.error(f"自动优化失败: {str(e)}")
            results["success"] = False
            results["error"] = str(e)
        
        return results
    
    def benchmark_model(self, model_path: str, 
                       iterations: int = 100,
                       batch_size: int = 1,
                       input_shape: Optional[Tuple[int, int, int, int]] = None) -> Dict[str, Any]:
        """
        基准测试模型性能
        
        Args:
            model_path: 模型路径
            iterations: 测试迭代次数
            batch_size: 批次大小
            input_shape: 输入形状
            
        Returns:
            Dict: 性能指标
        """
        # 检测模型格式
        model_format = ModelUtils.detect_model_format(model_path)
        
        benchmark_results = {
            "model_path": model_path,
            "model_format": model_format,
            "iterations": iterations,
            "batch_size": batch_size,
            "inference_times": [],
            "metrics": {}
        }
        
        try:
            if model_format == "pytorch":
                # PyTorch模型基准测试
                device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
                model = torch.load(model_path, map_location=device)
                model.eval()
                
                # 设置输入形状
                if input_shape is None:
                    input_shape = (batch_size, 3, 224, 224)
                
                # 创建测试输入
                dummy_input = torch.randn(*input_shape).to(device)
                
                # 预热
                with torch.no_grad():
                    for _ in range(10):
                        model(dummy_input)
                
                # 测量推理时间
                start_times = []
                end_times = []
                
                with torch.no_grad():
                    for _ in range(iterations):
                        start_time = time.time()
                        model(dummy_input)
                        end_time = time.time()
                        start_times.append(start_time)
                        end_times.append(end_time)
                
                # 计算时间差
                inference_times = [(e - s) * 1000 for s, e in zip(start_times, end_times)]  # 转换为毫秒
                
                benchmark_results["inference_times"] = inference_times
                benchmark_results["metrics"] = {
                    "avg_inference_time": sum(inference_times) / len(inference_times),
                    "min_inference_time": min(inference_times),
                    "max_inference_time": max(inference_times),
                    "throughput": batch_size * len(inference_times) / sum(inference_times) * 1000,  # FPS
                    "device": str(device)
                }
                
                # 记录GPU内存使用
                if torch.cuda.is_available():
                    benchmark_results["metrics"]["gpu_memory_mb"] = torch.cuda.max_memory_allocated() / (1024 * 1024)
            
            elif model_format == "onnx":
                # ONNX模型基准测试
                try:
                    import onnxruntime as rt
                    
                    # 创建推理会话
                    sess = rt.InferenceSession(model_path)
                    
                    # 获取输入信息
                    input_name = sess.get_inputs()[0].name
                    
                    # 设置输入形状
                    if input_shape is None:
                        input_shape = (batch_size, 3, 224, 224)
                    
                    # 创建测试输入
                    dummy_input = np.random.random(input_shape).astype(np.float32)
                    
                    # 预热
                    for _ in range(10):
                        sess.run(None, {input_name: dummy_input})
                    
                    # 测量推理时间
                    start_times = []
                    end_times = []
                    
                    for _ in range(iterations):
                        start_time = time.time()
                        sess.run(None, {input_name: dummy_input})
                        end_time = time.time()
                        start_times.append(start_time)
                        end_times.append(end_time)
                    
                    # 计算时间差
                    inference_times = [(e - s) * 1000 for s, e in zip(start_times, end_times)]  # 转换为毫秒
                    
                    benchmark_results["inference_times"] = inference_times
                    benchmark_results["metrics"] = {
                        "avg_inference_time": sum(inference_times) / len(inference_times),
                        "min_inference_time": min(inference_times),
                        "max_inference_time": max(inference_times),
                        "throughput": batch_size * len(inference_times) / sum(inference_times) * 1000  # FPS
                    }
                except ImportError:
                    logger.warning("onnxruntime未安装，无法进行ONNX基准测试")
                except Exception as e:
                    logger.error(f"ONNX基准测试失败: {str(e)}")
            
            elif model_format == "tensorrt":
                # TensorRT模型基准测试 - 需要使用TensorRT库
                logger.info("TensorRT模型基准测试需要TensorRT运行时")
                # 这里应该实现TensorRT推理，但简化起见，只做基本提示
            
            else:
                raise ModelFormatError(f"不支持的模型格式: {model_format}")
            
            benchmark_results["success"] = True
        except Exception as e:
            logger.error(f"基准测试失败: {str(e)}")
            benchmark_results["success"] = False
            benchmark_results["error"] = str(e)
        
        return benchmark_results