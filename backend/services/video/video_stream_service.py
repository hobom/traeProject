import os
import subprocess
import asyncio
import logging
import time
import json
from datetime import datetime
from typing import Optional, Dict, Any, Tuple, List
from dataclasses import dataclass
import threading
from contextlib import asynccontextmanager

import cv2
import numpy as np
from sqlalchemy.orm import Session
from fastapi import WebSocket

from models.video import VideoSource, StreamInstance, StreamStatus, StreamType
from schemas.video import StartStreamRequest, VideoSourceStats
from utils.file_utils import ensure_directory_exists

logger = logging.getLogger(__name__)


@dataclass
class FrameData:
    """帧数据封装"""
    frame: np.ndarray
    timestamp: float
    frame_id: int


class VideoStreamService:
    """视频流服务类"""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.ffmpeg_path = config.get("ffmpeg_path", "ffmpeg")
        self.streams_root = config.get("streams_root", "/app/streams")
        self.rtsp_server_port_range = config.get("rtsp_server_port_range", (8554, 8654))
        self.websocket_port_range = config.get("websocket_port_range", (9000, 9100))
        
        # 确保目录存在
        self.ensure_directories()
        
        # 活跃流实例映射
        self.active_streams: Dict[int, Dict[str, Any]] = {}
        self.next_rtsp_port = self.rtsp_server_port_range[0]
        self.next_websocket_port = self.websocket_port_range[0]
        
        # 线程锁
        self.lock = threading.Lock()
        
        logger.info(f"视频流服务初始化完成，FFmpeg路径: {self.ffmpeg_path}")
    
    def ensure_directories(self):
        """确保必要的目录存在"""
        directories = [
            self.streams_root,
            os.path.join(self.streams_root, "hls"),
            os.path.join(self.streams_root, "snapshots"),
            os.path.join(self.streams_root, "logs"),
            os.path.join(self.streams_root, "configs")
        ]
        
        for directory in directories:
            ensure_directory_exists(directory)
    
    def get_next_rtsp_port(self) -> int:
        """获取下一个可用的RTSP服务器端口"""
        with self.lock:
            port = self.next_rtsp_port
            self.next_rtsp_port += 1
            if self.next_rtsp_port > self.rtsp_server_port_range[1]:
                self.next_rtsp_port = self.rtsp_server_port_range[0]
            return port
    
    def get_next_websocket_port(self) -> int:
        """获取下一个可用的WebSocket端口"""
        with self.lock:
            port = self.next_websocket_port
            self.next_websocket_port += 1
            if self.next_websocket_port > self.websocket_port_range[1]:
                self.next_websocket_port = self.websocket_port_range[0]
            return port
    
    def build_ffmpeg_command(self, video_source: VideoSource, instance: StreamInstance, 
                           start_request: StartStreamRequest) -> List[str]:
        """构建FFmpeg命令"""
        command = [
            self.ffmpeg_path,
            "-loglevel", "warning",
            "-reconnect", "1",
            "-reconnect_at_eof", "1",
            "-reconnect_streamed", "1",
            "-reconnect_delay_max", f"{video_source.reconnect_interval}"
        ]
        
        # 输入URL
        input_url = video_source.stream_url
        
        # 如果有认证信息，添加到URL中
        if video_source.username and video_source.password:
            # 解析URL，添加认证信息
            import urllib.parse
            parsed = urllib.parse.urlparse(input_url)
            if not parsed.netloc.split('@')[-1] == parsed.netloc:  # 检查是否已有认证
                input_url = urllib.parse.urlunparse((
                    parsed.scheme,
                    f"{video_source.username}:{video_source.password}@{parsed.netloc}",
                    parsed.path,
                    parsed.params,
                    parsed.query,
                    parsed.fragment
                ))
        
        # 处理不同类型的视频源
        if video_source.stream_type == StreamType.WEBCAM:
            command.extend([
                "-f", "v4l2",
                "-input_format", "mjpeg",
                "-i", input_url
            ])
        else:
            command.extend(["-i", input_url])
        
        # 帧率控制
        if video_source.fps:
            command.extend(["-r", str(video_source.fps)])
        
        # 输出流配置
        outputs = []
        
        # WebSocket输出（默认启用）
        if start_request.enable_websocket:
            websocket_port = self.get_next_websocket_port()
            instance.websocket_port = websocket_port
            websocket_output = [
                "-map", "0:v",
                "-c:v", "mjpeg",
                "-q:v", "2",
                "-f", "mjpeg",
                f"http://127.0.0.1:{websocket_port}/feed.ffm"
            ]
            outputs.extend(websocket_output)
            instance.internal_url = f"ws://127.0.0.1:{websocket_port}/feed"
        
        # HLS输出
        if start_request.enable_hls:
            hls_output_dir = os.path.join(self.streams_root, "hls", str(instance.id))
            ensure_directory_exists(hls_output_dir)
            hls_output = [
                "-map", "0:v",
                "-c:v", "h264",
                "-preset", "ultrafast",
                "-tune", "zerolatency",
                "-hls_time", "2",
                "-hls_list_size", "3",
                "-f", "hls",
                os.path.join(hls_output_dir, "index.m3u8")
            ]
            outputs.extend(hls_output)
        
        # RTSP输出
        rtsp_port = self.get_next_rtsp_port()
        instance.rtsp_server_port = rtsp_port
        rtsp_output = [
            "-map", "0:v",
            "-c:v", "copy" if video_source.stream_type != StreamType.WEBCAM else "libx264",
            "-f", "rtsp",
            f"rtsp://127.0.0.1:{rtsp_port}/{instance.id}.sdp"
        ]
        outputs.extend(rtsp_output)
        
        command.extend(outputs)
        return command
    
    def start_rtsp_server(self, port: int) -> subprocess.Popen:
        """启动RTSP服务器"""
        rtsp_command = [
            "ffmpeg",
            "-loglevel", "warning",
            "-listen", "1",
            "-i", "-",
            "-c:v", "copy",
            "-f", "rtsp",
            f"rtsp://0.0.0.0:{port}/"
        ]
        
        process = subprocess.Popen(
            rtsp_command,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True
        )
        
        return process
    
    def start_websocket_server(self, port: int) -> subprocess.Popen:
        """启动WebSocket服务器"""
        # 使用nodejs和websocket-server模块
        # 注意：这需要安装相应的依赖
        ws_command = [
            "node",
            "-e",
            f"const http = require('http');
            const ws = require('ws');
            const server = http.createServer();
            const wss = new ws.Server({{ noServer: true }});
            
            wss.on('connection', function connection(ws) {{
              // WebSocket连接处理
            }});
            
            server.on('upgrade', function upgrade(request, socket, head) {{
              wss.handleUpgrade(request, socket, head, function done(ws) {{
                wss.emit('connection', ws, request);
              }});
            }});
            
            server.listen({port});
            console.log('WebSocket server running on port {port}');"
        ]
        
        process = subprocess.Popen(
            ws_command,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True
        )
        
        return process
    
    def start_stream(self, db: Session, video_source_id: int, start_request: StartStreamRequest) -> StreamInstance:
        """启动视频流"""
        # 获取视频源
        video_source = db.query(VideoSource).filter(
            VideoSource.id == video_source_id,
            VideoSource.is_deleted == False
        ).first()
        
        if not video_source:
            raise ValueError(f"视频源不存在: {video_source_id}")
        
        try:
            # 创建流实例
            instance = StreamInstance(
                video_source_id=video_source_id,
                instance_name=f"{video_source.name}_stream_{int(time.time())}",
                status=StreamStatus.INACTIVE
            )
            db.add(instance)
            db.commit()
            db.refresh(instance)
            
            # 构建FFmpeg命令
            ffmpeg_command = self.build_ffmpeg_command(video_source, instance, start_request)
            
            logger.info(f"启动视频流: {video_source.name}, 命令: {' '.join(ffmpeg_command)}")
            
            # 启动FFmpeg进程
            ffmpeg_process = subprocess.Popen(
                ffmpeg_command,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True
            )
            
            # 启动RTSP服务器
            rtsp_process = self.start_rtsp_server(instance.rtsp_server_port)
            
            # 记录流实例信息
            with self.lock:
                self.active_streams[instance.id] = {
                    "ffmpeg_process": ffmpeg_process,
                    "rtsp_process": rtsp_process,
                    "video_source": video_source,
                    "start_time": datetime.utcnow(),
                    "last_frame_time": None,
                    "frame_count": 0
                }
            
            # 更新实例状态
            instance.ffmpeg_process_id = ffmpeg_process.pid
            instance.status = StreamStatus.ACTIVE
            instance.started_at = datetime.utcnow()
            instance.last_heartbeat = datetime.utcnow()
            
            # 更新视频源状态
            video_source.status = StreamStatus.ACTIVE
            
            db.commit()
            
            # 启动监控线程
            threading.Thread(
                target=self.monitor_stream,
                args=(db, instance.id),
                daemon=True
            ).start()
            
            logger.info(f"视频流启动成功: {instance.id}, 视频源: {video_source.name}")
            return instance
            
        except Exception as e:
            db.rollback()
            logger.error(f"启动视频流失败: {str(e)}")
            raise RuntimeError(f"启动视频流失败: {str(e)}")
    
    def stop_stream(self, db: Session, instance_id: int, save_snapshot: bool = False) -> None:
        """停止视频流"""
        # 获取流实例
        instance = db.query(StreamInstance).filter(StreamInstance.id == instance_id).first()
        if not instance:
            raise ValueError(f"流实例不存在: {instance_id}")
        
        try:
            # 从活跃流中获取进程信息
            with self.lock:
                stream_info = self.active_streams.pop(instance_id, None)
            
            if stream_info:
                # 终止FFmpeg进程
                if stream_info["ffmpeg_process"]:
                    try:
                        stream_info["ffmpeg_process"].terminate()
                        stream_info["ffmpeg_process"].wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        stream_info["ffmpeg_process"].kill()
                
                # 终止RTSP服务器
                if stream_info["rtsp_process"]:
                    try:
                        stream_info["rtsp_process"].terminate()
                        stream_info["rtsp_process"].wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        stream_info["rtsp_process"].kill()
            
            # 保存快照（如果需要）
            if save_snapshot:
                self.save_snapshot(db, instance)
            
            # 更新状态
            instance.status = StreamStatus.STOPPED
            instance.stopped_at = datetime.utcnow()
            
            # 检查是否还有其他活跃实例
            active_count = db.query(StreamInstance).filter(
                StreamInstance.video_source_id == instance.video_source_id,
                StreamInstance.status == StreamStatus.ACTIVE
            ).count()
            
            if active_count == 0:
                video_source = db.query(VideoSource).filter(
                    VideoSource.id == instance.video_source_id
                ).first()
                if video_source:
                    video_source.status = StreamStatus.INACTIVE
            
            db.commit()
            logger.info(f"视频流已停止: {instance_id}")
            
        except Exception as e:
            db.rollback()
            logger.error(f"停止视频流失败: {str(e)}")
            raise RuntimeError(f"停止视频流失败: {str(e)}")
    
    def pause_stream(self, db: Session, instance_id: int, save_snapshot: bool = False) -> None:
        """暂停视频流"""
        # 获取流实例
        instance = db.query(StreamInstance).filter(StreamInstance.id == instance_id).first()
        if not instance:
            raise ValueError(f"流实例不存在: {instance_id}")
        
        if instance.status != StreamStatus.ACTIVE:
            raise ValueError(f"流实例未处于活跃状态: {instance.status.value}")
        
        try:
            # 保存快照（如果需要）
            if save_snapshot:
                self.save_snapshot(db, instance)
            
            # 更新状态
            instance.status = StreamStatus.PAUSED
            
            # 暂停FFmpeg进程（发送SIGSTOP信号）
            with self.lock:
                stream_info = self.active_streams.get(instance_id)
                if stream_info and stream_info["ffmpeg_process"]:
                    try:
                        stream_info["ffmpeg_process"].send_signal(subprocess.signal.SIGSTOP)
                    except:
                        pass
            
            db.commit()
            logger.info(f"视频流已暂停: {instance_id}")
            
        except Exception as e:
            db.rollback()
            logger.error(f"暂停视频流失败: {str(e)}")
            raise RuntimeError(f"暂停视频流失败: {str(e)}")
    
    def resume_stream(self, db: Session, instance_id: int) -> None:
        """恢复视频流"""
        # 获取流实例
        instance = db.query(StreamInstance).filter(StreamInstance.id == instance_id).first()
        if not instance:
            raise ValueError(f"流实例不存在: {instance_id}")
        
        if instance.status != StreamStatus.PAUSED:
            raise ValueError(f"流实例未处于暂停状态: {instance.status.value}")
        
        try:
            # 恢复FFmpeg进程（发送SIGCONT信号）
            with self.lock:
                stream_info = self.active_streams.get(instance_id)
                if stream_info and stream_info["ffmpeg_process"]:
                    try:
                        stream_info["ffmpeg_process"].send_signal(subprocess.signal.SIGCONT)
                    except:
                        # 如果无法恢复，重新启动流
                        self.stop_stream(db, instance_id)
                        start_request = StartStreamRequest()
                        self.start_stream(db, instance.video_source_id, start_request)
                        return
            
            # 更新状态
            instance.status = StreamStatus.ACTIVE
            instance.last_heartbeat = datetime.utcnow()
            
            db.commit()
            logger.info(f"视频流已恢复: {instance_id}")
            
        except Exception as e:
            db.rollback()
            logger.error(f"恢复视频流失败: {str(e)}")
            raise RuntimeError(f"恢复视频流失败: {str(e)}")
    
    def save_snapshot(self, db: Session, instance: StreamInstance) -> None:
        """保存视频流快照"""
        try:
            # 创建快照目录
            snapshot_dir = os.path.join(self.streams_root, "snapshots", str(instance.video_source_id))
            ensure_directory_exists(snapshot_dir)
            
            # 构建快照文件名
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            snapshot_path = os.path.join(snapshot_dir, f"snapshot_{instance.id}_{timestamp}.jpg")
            
            # 使用FFmpeg捕获一帧
            capture_cmd = [
                self.ffmpeg_path,
                "-loglevel", "warning",
                "-i", instance.internal_url or f"rtsp://127.0.0.1:{instance.rtsp_server_port}/{instance.id}.sdp",
                "-vframes", "1",
                "-q:v", "2",
                snapshot_path
            ]
            
            subprocess.run(capture_cmd, timeout=10)
            
            # 创建缩略图
            thumbnail_path = os.path.join(snapshot_dir, f"thumb_{instance.id}_{timestamp}.jpg")
            capture_cmd_thumb = [
                self.ffmpeg_path,
                "-loglevel", "warning",
                "-i", snapshot_path,
                "-vf", "scale=320:240",
                "-q:v", "3",
                thumbnail_path
            ]
            
            subprocess.run(capture_cmd_thumb, timeout=10)
            
            # 创建快照记录（这里简化处理，实际应该保存到数据库）
            logger.info(f"快照已保存: {snapshot_path}")
            
        except Exception as e:
            logger.error(f"保存快照失败: {str(e)}")
    
    def monitor_stream(self, db: Session, instance_id: int) -> None:
        """监控流实例状态"""
        logger.info(f"开始监控流实例: {instance_id}")
        
        while True:
            try:
                with self.lock:
                    stream_info = self.active_streams.get(instance_id)
                    if not stream_info:
                        break
                
                # 检查进程是否仍在运行
                if stream_info["ffmpeg_process"].poll() is not None:
                    # 进程已终止，更新状态
                    instance = db.query(StreamInstance).filter(StreamInstance.id == instance_id).first()
                    if instance:
                        instance.status = StreamStatus.ERROR
                        instance.last_error = "FFmpeg进程意外终止"
                        instance.error_count += 1
                        instance.stopped_at = datetime.utcnow()
                        db.commit()
                    
                    with self.lock:
                        self.active_streams.pop(instance_id, None)
                    
                    logger.error(f"流实例已终止: {instance_id}")
                    break
                
                # 更新心跳
                instance = db.query(StreamInstance).filter(StreamInstance.id == instance_id).first()
                if instance and instance.status == StreamStatus.ACTIVE:
                    instance.last_heartbeat = datetime.utcnow()
                    db.commit()
                
                # 休眠一段时间
                time.sleep(5)
                
            except Exception as e:
                logger.error(f"监控流实例时出错: {str(e)}")
                time.sleep(5)
    
    def get_stream_stats(self, video_source_id: int, db: Session) -> VideoSourceStats:
        """获取视频源统计信息"""
        # 获取视频源
        video_source = db.query(VideoSource).filter(VideoSource.id == video_source_id).first()
        if not video_source:
            raise ValueError(f"视频源不存在: {video_source_id}")
        
        # 获取活跃实例数
        active_instances = db.query(StreamInstance).filter(
            StreamInstance.video_source_id == video_source_id,
            StreamInstance.status == StreamStatus.ACTIVE
        ).count()
        
        # 计算正常运行时间
        uptime_seconds = 0
        if active_instances > 0:
            earliest_start = db.query(StreamInstance.started_at).filter(
                StreamInstance.video_source_id == video_source_id,
                StreamInstance.status == StreamStatus.ACTIVE
            ).order_by(StreamInstance.started_at).first()
            
            if earliest_start and earliest_start[0]:
                uptime_seconds = int((datetime.utcnow() - earliest_start[0]).total_seconds())
        
        # 计算错误率
        total_instances = db.query(StreamInstance).filter(
            StreamInstance.video_source_id == video_source_id
        ).count()
        
        error_instances = db.query(StreamInstance).filter(
            StreamInstance.video_source_id == video_source_id,
            StreamInstance.status == StreamStatus.ERROR
        ).count()
        
        error_rate = (error_instances / total_instances * 100) if total_instances > 0 else 0
        
        # 构建统计信息
        stats = VideoSourceStats(
            source_id=video_source_id,
            source_name=video_source.name,
            current_status=video_source.status,
            active_instances=active_instances,
            average_fps=video_source.fps or 0,
            total_frames_processed=0,  # 需要从其他表中获取
            error_rate=error_rate,
            uptime_seconds=uptime_seconds
        )
        
        return stats
    
    @asynccontextmanager
    async def websocket_stream(self, instance_id: int, websocket: WebSocket):
        """WebSocket视频流上下文管理器"""
        try:
            # 建立WebSocket连接
            await websocket.accept()
            logger.info(f"WebSocket连接已建立: {instance_id}")
            
            # 检查流实例是否存在
            with self.lock:
                stream_info = self.active_streams.get(instance_id)
                if not stream_info:
                    await websocket.send_json({"error": "流实例不存在或未运行"})
                    await websocket.close()
                    return
            
            # 获取流URL
            instance = StreamInstance(id=instance_id)
            if instance.websocket_port:
                stream_url = f"ws://127.0.0.1:{instance.websocket_port}/feed"
                
                # 这里应该有代码来转发视频流到WebSocket
                # 简化处理，实际需要实现流转发逻辑
                await websocket.send_text("视频流已开始传输")
                
                # 保持连接
                while True:
                    await asyncio.sleep(1)
                    
        except Exception as e:
            logger.error(f"WebSocket流处理错误: {str(e)}")
            await websocket.send_json({"error": str(e)})
        finally:
            try:
                await websocket.close()
            except:
                pass
            logger.info(f"WebSocket连接已关闭: {instance_id}")