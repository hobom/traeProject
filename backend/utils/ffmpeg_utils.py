import os
import subprocess
import logging
import tempfile
import time
from typing import Optional, Dict, List, Tuple, Any, Union
from datetime import datetime

import numpy as np
import cv2

logger = logging.getLogger(__name__)


class FFmpegError(Exception):
    """FFmpeg执行错误"""
    pass


class FFmpegUtils:
    """FFmpeg工具类，提供视频处理相关功能"""
    
    def __init__(self, ffmpeg_path: str = "ffmpeg", ffprobe_path: str = "ffprobe"):
        """初始化FFmpeg工具
        
        Args:
            ffmpeg_path: FFmpeg可执行文件路径
            ffprobe_path: FFprobe可执行文件路径
        """
        self.ffmpeg_path = ffmpeg_path
        self.ffprobe_path = ffprobe_path
        
        # 验证FFmpeg和FFprobe是否可用
        self._validate_commands()
    
    def _validate_commands(self):
        """验证FFmpeg和FFprobe命令是否可用"""
        try:
            subprocess.run(
                [self.ffmpeg_path, "-version"],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=True
            )
            subprocess.run(
                [self.ffprobe_path, "-version"],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=True
            )
        except (subprocess.SubprocessError, FileNotFoundError) as e:
            logger.error(f"FFmpeg或FFprobe不可用: {str(e)}")
            raise RuntimeError(f"FFmpeg或FFprobe不可用: {str(e)}")
    
    def get_video_info(self, video_path: str) -> Dict[str, Any]:
        """获取视频文件信息
        
        Args:
            video_path: 视频文件路径
            
        Returns:
            包含视频信息的字典
        """
        if not os.path.exists(video_path):
            raise FileNotFoundError(f"视频文件不存在: {video_path}")
        
        try:
            command = [
                self.ffprobe_path,
                "-v", "quiet",
                "-print_format", "json",
                "-show_format",
                "-show_streams",
                video_path
            ]
            
            result = subprocess.run(
                command,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=True,
                text=True
            )
            
            import json
            info = json.loads(result.stdout)
            
            # 提取关键信息
            video_stream = None
            for stream in info.get("streams", []):
                if stream.get("codec_type") == "video":
                    video_stream = stream
                    break
            
            audio_stream = None
            for stream in info.get("streams", []):
                if stream.get("codec_type") == "audio":
                    audio_stream = stream
                    break
            
            # 构建返回结果
            video_info = {
                "format": info.get("format", {}),
                "video": video_stream,
                "audio": audio_stream,
                "duration": float(info.get("format", {}).get("duration", 0)),
                "size": int(info.get("format", {}).get("size", 0)),
                "bit_rate": int(info.get("format", {}).get("bit_rate", 0))
            }
            
            # 添加视频特定信息
            if video_stream:
                video_info["width"] = video_stream.get("width")
                video_info["height"] = video_stream.get("height")
                video_info["fps"] = eval(video_stream.get("r_frame_rate", "0/1"))
                video_info["codec"] = video_stream.get("codec_name")
            
            return video_info
            
        except subprocess.CalledProcessError as e:
            error_msg = e.stderr or "未知错误"
            logger.error(f"获取视频信息失败: {error_msg}")
            raise FFmpegError(f"获取视频信息失败: {error_msg}")
        except Exception as e:
            logger.error(f"获取视频信息时发生错误: {str(e)}")
            raise
    
    def extract_frames(self, video_path: str, output_dir: str,
                     frame_count: int = 10, quality: int = 2) -> List[str]:
        """从视频中提取帧
        
        Args:
            video_path: 视频文件路径
            output_dir: 输出目录
            frame_count: 提取的帧数
            quality: JPEG质量 (1-31, 1为最佳质量)
            
        Returns:
            提取的帧文件路径列表
        """
        if not os.path.exists(video_path):
            raise FileNotFoundError(f"视频文件不存在: {video_path}")
        
        # 确保输出目录存在
        os.makedirs(output_dir, exist_ok=True)
        
        try:
            # 获取视频信息
            video_info = self.get_video_info(video_path)
            duration = video_info["duration"]
            
            if duration <= 0:
                raise ValueError("无法确定视频时长")
            
            # 计算采样时间点
            time_points = []
            for i in range(frame_count):
                time_points.append(duration * (i + 1) / (frame_count + 1))
            
            # 提取帧
            frame_paths = []
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            
            for i, time_point in enumerate(time_points):
                output_file = os.path.join(
                    output_dir,
                    f"frame_{timestamp}_{i:03d}.jpg"
                )
                
                command = [
                    self.ffmpeg_path,
                    "-v", "quiet",
                    "-ss", f"{time_point:.2f}",
                    "-i", video_path,
                    "-vframes", "1",
                    "-q:v", str(quality),
                    output_file
                ]
                
                subprocess.run(
                    command,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    check=True
                )
                
                frame_paths.append(output_file)
                logger.debug(f"提取帧: {output_file}")
            
            logger.info(f"成功提取{len(frame_paths)}帧")
            return frame_paths
            
        except subprocess.CalledProcessError as e:
            error_msg = e.stderr or "未知错误"
            logger.error(f"提取帧失败: {error_msg}")
            raise FFmpegError(f"提取帧失败: {error_msg}")
        except Exception as e:
            logger.error(f"提取帧时发生错误: {str(e)}")
            raise
    
    def capture_single_frame(self, video_path: str, output_path: str,
                           time_point: float = 0, quality: int = 2) -> str:
        """捕获视频中的单个帧
        
        Args:
            video_path: 视频文件路径
            output_path: 输出图像路径
            time_point: 捕获的时间点（秒）
            quality: JPEG质量 (1-31, 1为最佳质量)
            
        Returns:
            输出图像路径
        """
        if not os.path.exists(video_path):
            raise FileNotFoundError(f"视频文件不存在: {video_path}")
        
        # 确保输出目录存在
        os.makedirs(os.path.dirname(output_path), exist_ok=True)
        
        try:
            command = [
                self.ffmpeg_path,
                "-v", "quiet",
                "-ss", f"{time_point:.2f}",
                "-i", video_path,
                "-vframes", "1",
                "-q:v", str(quality),
                output_path
            ]
            
            subprocess.run(
                command,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=True
            )
            
            logger.debug(f"捕获单帧: {output_path}")
            return output_path
            
        except subprocess.CalledProcessError as e:
            error_msg = e.stderr or "未知错误"
            logger.error(f"捕获单帧失败: {error_msg}")
            raise FFmpegError(f"捕获单帧失败: {error_msg}")
        except Exception as e:
            logger.error(f"捕获单帧时发生错误: {str(e)}")
            raise
    
    def transcode_video(self, input_path: str, output_path: str,
                       codec: str = "libx264", quality: int = 23,
                       width: Optional[int] = None, height: Optional[int] = None,
                       fps: Optional[float] = None,
                       audio_codec: Optional[str] = "aac") -> str:
        """转码视频
        
        Args:
            input_path: 输入视频路径
            output_path: 输出视频路径
            codec: 视频编码器 (libx264, libx265, h264_nvenc等)
            quality: 视频质量 (0-51, 较低的值意味着更高的质量)
            width: 输出视频宽度
            height: 输出视频高度
            fps: 输出视频帧率
            audio_codec: 音频编码器 (None表示禁用音频)
            
        Returns:
            输出视频路径
        """
        if not os.path.exists(input_path):
            raise FileNotFoundError(f"输入视频文件不存在: {input_path}")
        
        # 确保输出目录存在
        os.makedirs(os.path.dirname(output_path), exist_ok=True)
        
        try:
            command = [
                self.ffmpeg_path,
                "-v", "info",
                "-i", input_path,
                "-c:v", codec,
                "-crf", str(quality)
            ]
            
            # 添加尺寸调整
            if width or height:
                if width and height:
                    command.extend(["-vf", f"scale={width}:{height}"])
                elif width:
                    command.extend(["-vf", f"scale={width}:-1"])
                elif height:
                    command.extend(["-vf", f"scale=-1:{height}"])
            
            # 添加帧率设置
            if fps:
                command.extend(["-r", str(fps)])
            
            # 处理音频
            if audio_codec:
                command.extend(["-c:a", audio_codec])
            else:
                command.extend(["-an"])  # 禁用音频
            
            # 优化参数
            if codec == "libx264":
                command.extend([
                    "-preset", "medium",  # 编码速度和压缩率的平衡
                    "-tune", "film"  # 适合大多数视频
                ])
            
            # 添加输出路径
            command.append(output_path)
            
            logger.info(f"开始转码视频: {input_path} -> {output_path}")
            start_time = time.time()
            
            result = subprocess.run(
                command,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=True,
                text=True
            )
            
            elapsed_time = time.time() - start_time
            logger.info(f"转码完成，耗时: {elapsed_time:.2f}秒")
            
            return output_path
            
        except subprocess.CalledProcessError as e:
            error_msg = e.stderr or "未知错误"
            logger.error(f"视频转码失败: {error_msg}")
            raise FFmpegError(f"视频转码失败: {error_msg}")
        except Exception as e:
            logger.error(f"视频转码时发生错误: {str(e)}")
            raise
    
    def create_hls_stream(self, input_path: str, output_dir: str,
                         segment_time: int = 4, playlist_name: str = "index.m3u8",
                         codec: str = "libx264", quality: int = 23,
                         width: Optional[int] = None, height: Optional[int] = None) -> str:
        """创建HLS流媒体
        
        Args:
            input_path: 输入视频路径
            output_dir: 输出目录
            segment_time: 每个片段的时长（秒）
            playlist_name: 播放列表文件名
            codec: 视频编码器
            quality: 视频质量
            width: 输出视频宽度
            height: 输出视频高度
            
        Returns:
            播放列表文件路径
        """
        if not os.path.exists(input_path):
            raise FileNotFoundError(f"输入视频文件不存在: {input_path}")
        
        # 确保输出目录存在
        os.makedirs(output_dir, exist_ok=True)
        
        # 构建输出文件路径
        playlist_path = os.path.join(output_dir, playlist_name)
        segment_pattern = os.path.join(output_dir, "segment_%03d.ts")
        
        try:
            command = [
                self.ffmpeg_path,
                "-v", "info",
                "-i", input_path,
                "-c:v", codec,
                "-crf", str(quality),
                "-preset", "medium",
                "-tune", "film",
                "-hls_time", str(segment_time),
                "-hls_list_size", "0",  # 保留所有片段
                "-hls_segment_filename", segment_pattern,
                "-f", "hls"
            ]
            
            # 添加尺寸调整
            if width or height:
                if width and height:
                    command.extend(["-vf", f"scale={width}:{height}"])
                elif width:
                    command.extend(["-vf", f"scale={width}:-1"])
                elif height:
                    command.extend(["-vf", f"scale=-1:{height}"])
            
            # 添加输出路径
            command.append(playlist_path)
            
            logger.info(f"开始创建HLS流: {input_path} -> {output_dir}")
            start_time = time.time()
            
            result = subprocess.run(
                command,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=True,
                text=True
            )
            
            elapsed_time = time.time() - start_time
            logger.info(f"HLS流创建完成，耗时: {elapsed_time:.2f}秒")
            
            return playlist_path
            
        except subprocess.CalledProcessError as e:
            error_msg = e.stderr or "未知错误"
            logger.error(f"创建HLS流失败: {error_msg}")
            raise FFmpegError(f"创建HLS流失败: {error_msg}")
        except Exception as e:
            logger.error(f"创建HLS流时发生错误: {str(e)}")
            raise
    
    def capture_rtsp_frame(self, rtsp_url: str, output_path: str,
                          timeout: int = 10, quality: int = 2) -> str:
        """从RTSP流中捕获一帧
        
        Args:
            rtsp_url: RTSP流URL
            output_path: 输出图像路径
            timeout: 超时时间（秒）
            quality: JPEG质量
            
        Returns:
            输出图像路径
        """
        # 确保输出目录存在
        os.makedirs(os.path.dirname(output_path), exist_ok=True)
        
        try:
            command = [
                self.ffmpeg_path,
                "-v", "quiet",
                "-timeout", str(timeout * 1000000),  # FFmpeg超时单位为微秒
                "-i", rtsp_url,
                "-vframes", "1",
                "-q:v", str(quality),
                output_path
            ]
            
            subprocess.run(
                command,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=True,
                timeout=timeout * 2  # 外部超时时间为内部的两倍
            )
            
            logger.debug(f"从RTSP流捕获帧: {output_path}")
            return output_path
            
        except subprocess.TimeoutExpired:
            logger.error(f"RTSP流捕获超时: {rtsp_url}")
            raise FFmpegError(f"RTSP流捕获超时: {rtsp_url}")
        except subprocess.CalledProcessError as e:
            error_msg = e.stderr or "未知错误"
            logger.error(f"RTSP流捕获失败: {error_msg}")
            raise FFmpegError(f"RTSP流捕获失败: {error_msg}")
        except Exception as e:
            logger.error(f"RTSP流捕获时发生错误: {str(e)}")
            raise
    
    def calculate_video_fps(self, video_path: str, sample_duration: int = 5) -> float:
        """计算视频的实际帧率
        
        Args:
            video_path: 视频文件路径
            sample_duration: 采样时长（秒）
            
        Returns:
            实际帧率
        """
        if not os.path.exists(video_path):
            raise FileNotFoundError(f"视频文件不存在: {video_path}")
        
        try:
            # 创建临时目录用于存储帧
            with tempfile.TemporaryDirectory() as temp_dir:
                command = [
                    self.ffmpeg_path,
                    "-v", "quiet",
                    "-ss", "0",
                    "-t", str(sample_duration),
                    "-i", video_path,
                    "-vf", "fps=30",  # 输出足够多的帧
                    "-f", "image2",
                    os.path.join(temp_dir, "frame_%06d.jpg")
                ]
                
                subprocess.run(
                    command,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    check=True
                )
                
                # 统计捕获的帧数
                frame_files = [f for f in os.listdir(temp_dir) if f.startswith("frame_")]
                actual_fps = len(frame_files) / sample_duration
                
                logger.debug(f"视频实际帧率: {actual_fps:.2f} FPS")
                return actual_fps
                
        except subprocess.CalledProcessError as e:
            error_msg = e.stderr or "未知错误"
            logger.error(f"计算视频帧率失败: {error_msg}")
            raise FFmpegError(f"计算视频帧率失败: {error_msg}")
        except Exception as e:
            logger.error(f"计算视频帧率时发生错误: {str(e)}")
            raise
    
    def convert_to_onnx_compatible(self, input_path: str, output_path: str) -> str:
        """将视频转换为ONNX推理兼容格式
        
        Args:
            input_path: 输入视频路径
            output_path: 输出视频路径
            
        Returns:
            输出视频路径
        """
        # 对于视频处理模型，通常需要特定分辨率、帧率和格式
        # 这里使用1080p分辨率，30fps，H.264编码
        return self.transcode_video(
            input_path=input_path,
            output_path=output_path,
            codec="libx264",
            quality=18,  # 较高质量
            width=1920,
            height=1080,
            fps=30,
            audio_codec=None  # 通常模型只处理视频，不需要音频
        )
    
    def estimate_stream_bandwidth(self, input_url: str, sample_duration: int = 10) -> Dict[str, Any]:
        """估计流媒体的带宽需求
        
        Args:
            input_url: 输入流URL或文件路径
            sample_duration: 采样时长（秒）
            
        Returns:
            包含带宽估计信息的字典
        """
        try:
            with tempfile.NamedTemporaryFile(suffix=".ts") as temp_file:
                command = [
                    self.ffmpeg_path,
                    "-v", "quiet",
                    "-t", str(sample_duration),
                    "-i", input_url,
                    "-c", "copy",
                    temp_file.name
                ]
                
                start_time = time.time()
                subprocess.run(
                    command,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    check=True
                )
                elapsed_time = time.time() - start_time
                
                # 获取临时文件大小
                file_size = os.path.getsize(temp_file.name)
                
                # 计算带宽（字节/秒）
                bandwidth_bytes = file_size / sample_duration
                bandwidth_kbps = bandwidth_bytes * 8 / 1024  # 转换为kbps
                bandwidth_mbps = bandwidth_kbps / 1024  # 转换为Mbps
                
                # 获取流信息
                stream_info = self.get_video_info(input_url)
                
                return {
                    "estimated_bandwidth_mbps": bandwidth_mbps,
                    "estimated_bandwidth_kbps": bandwidth_kbps,
                    "sample_file_size_bytes": file_size,
                    "sample_duration_seconds": sample_duration,
                    "actual_download_time_seconds": elapsed_time,
                    "video_info": stream_info
                }
                
        except subprocess.CalledProcessError as e:
            error_msg = e.stderr or "未知错误"
            logger.error(f"估计流媒体带宽失败: {error_msg}")
            raise FFmpegError(f"估计流媒体带宽失败: {error_msg}")
        except Exception as e:
            logger.error(f"估计流媒体带宽时发生错误: {str(e)}")
            raise
    
    def create_thumbnail(self, input_path: str, output_path: str,
                        width: int = 320, height: int = 240) -> str:
        """创建视频缩略图
        
        Args:
            input_path: 输入视频路径
            output_path: 输出缩略图路径
            width: 缩略图宽度
            height: 缩略图高度
            
        Returns:
            输出缩略图路径
        """
        # 首先捕获一帧
        with tempfile.NamedTemporaryFile(suffix=".jpg") as temp_frame:
            # 在视频中间位置捕获一帧
            video_info = self.get_video_info(input_path)
            time_point = video_info["duration"] / 2
            
            self.capture_single_frame(input_path, temp_frame.name, time_point)
            
            # 然后调整大小
            try:
                command = [
                    self.ffmpeg_path,
                    "-v", "quiet",
                    "-i", temp_frame.name,
                    "-vf", f"scale={width}:{height}",
                    "-q:v", "3",
                    output_path
                ]
                
                subprocess.run(
                    command,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    check=True
                )
                
                logger.debug(f"创建缩略图: {output_path}")
                return output_path
                
            except subprocess.CalledProcessError as e:
                error_msg = e.stderr or "未知错误"
                logger.error(f"创建缩略图失败: {error_msg}")
                raise FFmpegError(f"创建缩略图失败: {error_msg}")
            except Exception as e:
                logger.error(f"创建缩略图时发生错误: {str(e)}")
                raise