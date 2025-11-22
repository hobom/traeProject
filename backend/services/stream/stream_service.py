import os
import subprocess
import threading
import time
import json
from datetime import datetime
from typing import Dict, Any, Optional
import logging
import psutil
import re

from config.config import settings
from core.database import get_db
from models.stream import Stream, StreamStatus

logger = logging.getLogger(__name__)


class StreamService:
    """视频流服务类，处理视频流相关的业务逻辑"""
    
    def __init__(self):
        # 确保存储目录存在
        self.stream_storage_path = os.path.join(
            settings.LOCAL_STORAGE_PATH, 
            settings.STREAM_STORAGE_PATH
        )
        os.makedirs(self.stream_storage_path, exist_ok=True)
        
        self.recording_storage_path = os.path.join(
            settings.LOCAL_STORAGE_PATH, 
            settings.RECORDING_STORAGE_PATH
        )
        os.makedirs(self.recording_storage_path, exist_ok=True)
        
        # 存储活动的流处理进程和线程
        self.active_streams = {}
        self.active_recordings = {}
        
        # 流健康状态缓存
        self.stream_health_cache = {}
    
    def _get_stream_db(self, stream_id: int) -> Optional[Stream]:
        """从数据库获取流信息"""
        db = next(get_db())
        try:
            return db.query(Stream).filter(Stream.id == stream_id).first()
        finally:
            db.close()
    
    def _generate_stream_command(self, stream: Stream) -> str:
        """生成FFmpeg命令"""
        # 构建RTSP URL（如果有认证信息）
        stream_url = stream.url
        if stream.username and stream.password:
            # 替换URL中的用户名密码部分
            if '://' in stream_url:
                parts = stream_url.split('://')
                if '@' in parts[1]:
                    # 如果URL中已经有认证信息，替换它
                    stream_url = f"{parts[0]}://{stream.username}:{stream.password}@{parts[1].split('@')[1]}"
                else:
                    # 否则添加认证信息
                    stream_url = f"{parts[0]}://{stream.username}:{stream.password}@{parts[1]}"
            else:
                # 如果URL没有协议，假设是RTSP
                stream_url = f"rtsp://{stream.username}:{stream.password}@{stream_url}"
        
        # 根据流类型生成不同的FFmpeg命令
        if stream.stream_type == "RTSP" or stream.stream_type == "RTMP":
            # 对于RTSP/RTMP流，我们将其转换为HLS格式以便网页播放
            hls_path = os.path.join(self.stream_storage_path, f"stream_{stream.id}")
            os.makedirs(hls_path, exist_ok=True)
            
            # 基础FFmpeg命令
            cmd = [
                'ffmpeg', '-i', stream_url,
                '-c:v', 'libx264', '-preset', 'ultrafast', '-tune', 'zerolatency',
                '-c:a', 'aac', '-f', 'hls',
                '-hls_time', '1', '-hls_list_size', '3', '-hls_flags', 'delete_segments+append_list',
                '-hls_segment_filename', os.path.join(hls_path, 'segment_%03d.ts'),
                os.path.join(hls_path, 'playlist.m3u8')
            ]
            
            # 如果指定了分辨率，添加缩放参数
            if stream.resolution_width and stream.resolution_height:
                cmd.insert(4, '-vf')
                cmd.insert(5, f'scale={stream.resolution_width}:{stream.resolution_height}')
            
            return cmd
        
        elif stream.stream_type == "LOCAL_VIDEO":
            # 对于本地视频文件，直接流式传输
            hls_path = os.path.join(self.stream_storage_path, f"stream_{stream.id}")
            os.makedirs(hls_path, exist_ok=True)
            
            cmd = [
                'ffmpeg', '-i', stream.url,
                '-c:v', 'libx264', '-preset', 'ultrafast', '-tune', 'zerolatency',
                '-c:a', 'aac', '-f', 'hls',
                '-hls_time', '1', '-hls_list_size', '3', '-hls_flags', 'delete_segments+append_list',
                '-hls_segment_filename', os.path.join(hls_path, 'segment_%03d.ts'),
                os.path.join(hls_path, 'playlist.m3u8')
            ]
            
            return cmd
        
        else:
            # 其他流类型的命令
            raise ValueError(f"Unsupported stream type: {stream.stream_type}")
    
    async def start_stream(self, stream_id: int) -> bool:
        """启动视频流处理"""
        try:
            # 检查流是否已经在运行
            if stream_id in self.active_streams:
                logger.warning(f"Stream {stream_id} is already running")
                return True
            
            # 获取流信息
            stream = self._get_stream_db(stream_id)
            if not stream:
                logger.error(f"Stream {stream_id} not found in database")
                return False
            
            # 生成FFmpeg命令
            cmd = self._generate_stream_command(stream)
            logger.info(f"Starting stream {stream_id} with command: {' '.join(cmd)}")
            
            # 启动FFmpeg进程
            process = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                shell=False
            )
            
            # 保存进程信息
            self.active_streams[stream_id] = {
                'process': process,
                'start_time': datetime.now(),
                'stream_info': stream
            }
            
            # 启动监控线程
            monitor_thread = threading.Thread(
                target=self._monitor_stream, 
                args=(stream_id, process),
                daemon=True
            )
            monitor_thread.start()
            
            # 等待一段时间检查进程是否正常启动
            time.sleep(2)
            
            # 检查进程状态
            if process.poll() is not None:
                # 进程已经退出，说明启动失败
                stderr = process.stderr.read().decode('utf-8')
                logger.error(f"Stream {stream_id} failed to start: {stderr}")
                del self.active_streams[stream_id]
                return False
            
            logger.info(f"Stream {stream_id} started successfully")
            
            # 更新最后访问时间
            db = next(get_db())
            try:
                stream.last_accessed = datetime.now()
                db.commit()
            finally:
                db.close()
            
            return True
            
        except Exception as e:
            logger.error(f"Error starting stream {stream_id}: {str(e)}")
            # 清理资源
            if stream_id in self.active_streams:
                process = self.active_streams[stream_id]['process']
                if process.poll() is None:
                    process.terminate()
                    try:
                        process.wait(timeout=5)
                    except:
                        process.kill()
                del self.active_streams[stream_id]
            return False
    
    async def stop_stream(self, stream_id: int) -> bool:
        """停止视频流处理"""
        try:
            if stream_id not in self.active_streams:
                logger.warning(f"Stream {stream_id} is not running")
                return True
            
            process = self.active_streams[stream_id]['process']
            
            # 发送终止信号
            process.terminate()
            
            # 等待进程终止
            try:
                process.wait(timeout=5)
            except:
                # 超时后强制终止
                process.kill()
                process.wait(timeout=2)
            
            # 清理资源
            del self.active_streams[stream_id]
            
            # 如果正在录制，也停止录制
            if stream_id in self.active_recordings:
                await self.stop_recording(stream_id)
            
            logger.info(f"Stream {stream_id} stopped successfully")
            return True
            
        except Exception as e:
            logger.error(f"Error stopping stream {stream_id}: {str(e)}")
            return False
    
    def _monitor_stream(self, stream_id: int, process: subprocess.Popen):
        """监控流处理进程状态"""
        try:
            while True:
                # 检查进程是否还在运行
                if process.poll() is not None:
                    logger.warning(f"Stream {stream_id} process exited with code {process.returncode}")
                    # 清理资源
                    if stream_id in self.active_streams:
                        del self.active_streams[stream_id]
                    # 如果正在录制，也停止录制
                    if stream_id in self.active_recordings:
                        threading.Thread(target=self._stop_recording_sync, args=(stream_id,)).start()
                    # 更新数据库状态
                    db = next(get_db())
                    try:
                        stream = db.query(Stream).filter(Stream.id == stream_id).first()
                        if stream:
                            stream.status = StreamStatus.OFFLINE
                            db.commit()
                    finally:
                        db.close()
                    break
                
                # 更新健康状态
                self._update_stream_health(stream_id)
                
                # 休眠一段时间
                time.sleep(5)
                
        except Exception as e:
            logger.error(f"Error monitoring stream {stream_id}: {str(e)}")
    
    def _update_stream_health(self, stream_id: int):
        """更新流健康状态"""
        try:
            # 检查流进程是否存在
            if stream_id not in self.active_streams:
                self.stream_health_cache[stream_id] = {
                    'is_healthy': False,
                    'status': 'OFFLINE',
                    'last_check_time': datetime.now()
                }
                return
            
            # 获取流信息
            stream_info = self.active_streams[stream_id]['stream_info']
            
            # 检查HLS文件是否在更新
            hls_path = os.path.join(self.stream_storage_path, f"stream_{stream_id}")
            playlist_path = os.path.join(hls_path, 'playlist.m3u8')
            
            is_healthy = False
            frame_rate = None
            latency_ms = 1000  # 默认延迟
            
            if os.path.exists(playlist_path):
                # 检查文件修改时间
                last_modified = os.path.getmtime(playlist_path)
                time_diff = time.time() - last_modified
                
                # 如果文件在5秒内更新过，认为流是健康的
                if time_diff < 5:
                    is_healthy = True
                    
                    # 尝试解析FFmpeg输出获取帧率和延迟
                    # 注意：这是简化实现，实际项目中可能需要更复杂的逻辑
                    
                    # 计算延迟（基于最后一个segment的修改时间）
                    segment_files = sorted([f for f in os.listdir(hls_path) if f.endswith('.ts')])
                    if segment_files:
                        last_segment = os.path.join(hls_path, segment_files[-1])
                        if os.path.exists(last_segment):
                            segment_time_diff = time.time() - os.path.getmtime(last_segment)
                            latency_ms = min(segment_time_diff * 1000, 5000)  # 限制最大延迟为5秒
            
            # 更新健康状态缓存
            self.stream_health_cache[stream_id] = {
                'is_healthy': is_healthy,
                'status': 'ONLINE' if is_healthy else 'STALLED',
                'frame_rate': frame_rate or stream_info.frame_rate,
                'latency_ms': latency_ms,
                'packet_loss_rate': 0.0,  # 简化实现
                'last_check_time': datetime.now()
            }
            
        except Exception as e:
            logger.error(f"Error updating stream health for {stream_id}: {str(e)}")
    
    def is_stream_online(self, stream_id: int) -> bool:
        """检查流是否在线"""
        return stream_id in self.active_streams
    
    async def get_stream_health(self, stream_id: int) -> Dict[str, Any]:
        """获取流健康状态"""
        # 强制更新健康状态
        self._update_stream_health(stream_id)
        
        # 返回健康状态
        if stream_id in self.stream_health_cache:
            return self.stream_health_cache[stream_id]
        else:
            return {
                'is_healthy': False,
                'status': 'OFFLINE',
                'last_check_time': datetime.now()
            }
    
    async def start_recording(self, stream_id: int) -> bool:
        """开始录制视频流"""
        try:
            # 检查流是否在线
            if not self.is_stream_online(stream_id):
                logger.error(f"Cannot start recording: Stream {stream_id} is not running")
                return False
            
            # 检查是否已经在录制
            if stream_id in self.active_recordings:
                logger.warning(f"Stream {stream_id} is already being recorded")
                return True
            
            # 获取流信息
            stream = self._get_stream_db(stream_id)
            if not stream:
                logger.error(f"Stream {stream_id} not found in database")
                return False
            
            # 生成录制文件路径
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            recording_dir = os.path.join(self.recording_storage_path, str(stream_id))
            os.makedirs(recording_dir, exist_ok=True)
            recording_file = os.path.join(recording_dir, f"recording_{timestamp}.mp4")
            
            # 使用FFmpeg进行录制
            cmd = [
                'ffmpeg', '-i', stream.url,
                '-c:v', 'copy', '-c:a', 'copy',  # 直接复制流，不重新编码
                '-f', 'mp4', '-movflags', 'frag_keyframe+empty_moov',
                recording_file
            ]
            
            # 启动录制进程
            process = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                shell=False
            )
            
            # 保存录制信息
            self.active_recordings[stream_id] = {
                'process': process,
                'file_path': recording_file,
                'start_time': datetime.now()
            }
            
            # 启动监控线程
            monitor_thread = threading.Thread(
                target=self._monitor_recording, 
                args=(stream_id, process, stream.recording_duration),
                daemon=True
            )
            monitor_thread.start()
            
            logger.info(f"Started recording stream {stream_id} to {recording_file}")
            return True
            
        except Exception as e:
            logger.error(f"Error starting recording for stream {stream_id}: {str(e)}")
            # 清理资源
            if stream_id in self.active_recordings:
                process = self.active_recordings[stream_id]['process']
                if process.poll() is None:
                    process.terminate()
                    try:
                        process.wait(timeout=5)
                    except:
                        process.kill()
                del self.active_recordings[stream_id]
            return False
    
    async def stop_recording(self, stream_id: int) -> bool:
        """停止录制视频流"""
        try:
            if stream_id not in self.active_recordings:
                logger.warning(f"Stream {stream_id} is not being recorded")
                return True
            
            process = self.active_recordings[stream_id]['process']
            file_path = self.active_recordings[stream_id]['file_path']
            
            # 发送终止信号
            process.terminate()
            
            # 等待进程终止
            try:
                process.wait(timeout=5)
            except:
                # 超时后强制终止
                process.kill()
                process.wait(timeout=2)
            
            # 清理资源
            del self.active_recordings[stream_id]
            
            logger.info(f"Stopped recording stream {stream_id}, file saved to {file_path}")
            return True
            
        except Exception as e:
            logger.error(f"Error stopping recording for stream {stream_id}: {str(e)}")
            return False
    
    def _stop_recording_sync(self, stream_id: int):
        """同步版本的停止录制方法，用于线程中调用"""
        # 这里简单实现，实际项目中可能需要更复杂的逻辑
        try:
            if stream_id in self.active_recordings:
                process = self.active_recordings[stream_id]['process']
                process.terminate()
                try:
                    process.wait(timeout=5)
                except:
                    process.kill()
                del self.active_recordings[stream_id]
        except Exception as e:
            logger.error(f"Error in _stop_recording_sync for stream {stream_id}: {str(e)}")
    
    def _monitor_recording(self, stream_id: int, process: subprocess.Popen, duration: int):
        """监控录制进程"""
        try:
            # 设置录制结束时间
            end_time = time.time() + duration
            
            while True:
                # 检查进程是否还在运行
                if process.poll() is not None:
                    logger.warning(f"Recording process for stream {stream_id} exited with code {process.returncode}")
                    if stream_id in self.active_recordings:
                        del self.active_recordings[stream_id]
                    break
                
                # 检查是否达到录制时长
                if time.time() >= end_time:
                    logger.info(f"Recording duration reached for stream {stream_id}")
                    self._stop_recording_sync(stream_id)
                    break
                
                # 休眠一段时间
                time.sleep(1)
                
        except Exception as e:
            logger.error(f"Error monitoring recording for stream {stream_id}: {str(e)}")
            # 清理资源
            if stream_id in self.active_recordings:
                del self.active_recordings[stream_id]