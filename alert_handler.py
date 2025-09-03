# alert_handler.py
import os
import queue
import cv2
import requests
import threading
import time
import base64
import numpy as np
from typing import Dict, List, Optional
from logger import setup_logger

# 初始化日志
logger = setup_logger()

class AlertHandler:
    """警报处理器：生成警报视频、封装数据并调用后端接口，支持15秒警报间隔控制"""
    def __init__(
        self,
        alert_api: str,
        algorithm_id: str,
        alert_type: str,
        fps: int,
        video_quality: int,
        duration: int,
        video_save_dir: str,
        snap_save_dir: str
    ):
        self.alert_api = alert_api
        self.algorithm_id = algorithm_id
        self.alert_type = alert_type
        self.video_save_dir = video_save_dir
        self.snap_save_dir = snap_save_dir

        # 视频参数
        self.fps = fps
        self.duration = duration
        self.video_quality = video_quality

        # 警报队列与线程
        self.alert_queue = queue.Queue(maxsize=20)  # 最多缓存20个警报
        self.processing_thread = None
        self.running = False
        
        # 警报间隔控制（15秒）
        self.alert_interval = 15  # 秒
        self.last_alert_time = {}  # {stream_id: 上次警报时间戳}
        
        # 创建保存目录
        try:
            os.makedirs(video_save_dir, exist_ok=True)
            os.makedirs(snap_save_dir, exist_ok=True)
            logger.info(f"警报存储目录初始化完成：视频={video_save_dir}，图片={snap_save_dir}")
        except Exception as e:
            logger.error(f"警报存储目录创建失败：{e}")
            raise
    
    def start(self):
        """启动警报处理线程"""
        if self.running:
            logger.warning("警报处理器已在运行，无需重复启动")
            return
        
        self.running = True
        self.processing_thread = threading.Thread(
            target=self._processing_loop, daemon=True
        )
        self.processing_thread.start()
        logger.info("警报处理器启动成功")
    
    def stop(self):
        """停止警报处理线程"""
        self.running = False
        if self.processing_thread and self.processing_thread.is_alive():
            self.processing_thread.join(timeout=2.0)
        logger.info("警报处理器已停止")
    
    def handle_alert(self, alert_data: Dict):
        """将警报数据加入处理队列"""
        try:
            self.alert_queue.put(alert_data, block=False)
            logger.debug(f"警报数据已加入队列，当前队列大小：{self.alert_queue.qsize()}")
        except queue.Full:
            logger.warning("警报队列已满，丢弃当前警报")
    
    def _processing_loop(self):
        """警报处理循环：从队列中取数据并处理"""
        while self.running:
            try:
                alert_data = self.alert_queue.get(timeout=1.0)
                self._process_alert(alert_data)
                self.alert_queue.task_done()
            except queue.Empty:
                continue  # 队列为空时继续等待
            except Exception as e:
                logger.error(f"警报处理循环异常: {e}")
    
    def _process_alert(self, alert_data: Dict):
        """处理单个警报（包含15秒间隔控制）"""
        stream_id = alert_data["stream_id"]
        current_time = time.time()
        
        # 检查警报间隔
        if stream_id in self.last_alert_time:
            elapsed = current_time - self.last_alert_time[stream_id]
            if elapsed < self.alert_interval:
                logger.warning(
                    f"[{stream_id}] 警报间隔不足{self.alert_interval}秒（仅{elapsed:.1f}秒），跳过本次警报"
                )
                return
        
        # 提取警报数据
        frame = alert_data["frame"]
        frame_buffer = alert_data["frame_buffer"]
        detection_result = alert_data["detection_result"]
        
        # 生成时间戳（用于文件名）
        timestamp = int(current_time)
        
        # 生成警报视频和快照
        try:
            video_path = self._generate_alert_video(stream_id, frame_buffer, timestamp)
            snap_path = self._save_snapshot(stream_id, frame, timestamp)
            logger.info(
                f"[{stream_id}] 警报媒体生成完成：视频={video_path}，快照={snap_path}"
            )
        except Exception as e:
            logger.error(f"[{stream_id}] 警报媒体生成失败：{e}")
            return
        
        # 准备警报数据
        alert_payload = {
            "camId": stream_id,
            "strategy_id": self.algorithm_id,
            "alert_type": self.alert_type,
            "timestamp": timestamp,
            "confidence": detection_result.get("confidence", 0.0),
            "person_count": detection_result["extra"].get("person_count", 0),
            "file": {
                "imageUrl": snap_path,
                "videoUrl": video_path
            }
        }
        
        # 发送警报到后端
        self._send_alert_to_backend(alert_payload)
        
        # 更新最后警报时间
        self.last_alert_time[stream_id] = current_time
    
    def _generate_alert_video(self, stream_id: str, frames: List[np.ndarray], timestamp: int) -> str:
        """生成警报视频（基于帧缓冲区）"""
        if not frames:
            logger.warning(f"[{stream_id}] 帧缓冲区为空，无法生成视频")
            return ""
        
        # 计算需要的帧数（基于帧率和时长）
        required_frames = self.fps * self.duration
        frames_to_use = frames[-required_frames:] if len(frames) > required_frames else frames
        if not frames_to_use:
            logger.warning(f"[{stream_id}] 可用帧为空，无法生成视频")
            return ""
        
        # 创建视频文件名
        video_filename = f"{stream_id}_{self.alert_type}_{timestamp}.mp4"
        video_path = os.path.join(self.video_save_dir, video_filename)
        
        # 写入视频
        try:
            height, width = frames_to_use[0].shape[:2]
            fourcc = cv2.VideoWriter_fourcc(*"mp4v")  # MP4格式
            out = cv2.VideoWriter(
                video_path,
                fourcc,
                self.fps,
                (width, height)
            )
            
            for frame in frames_to_use:
                out.write(frame)
            
            out.release()
            return video_path
        except Exception as e:
            logger.error(f"[{stream_id}] 视频生成失败：{e}")
            if os.path.exists(video_path):
                os.remove(video_path)  # 清理失败的文件
            return ""
    
    def _save_snapshot(self, stream_id: str, frame: np.ndarray, timestamp: int) -> str:
        """保存警报快照（当前帧）"""
        snap_filename = f"{stream_id}_{self.alert_type}_{timestamp}.jpg"
        snap_path = os.path.join(self.snap_save_dir, snap_filename)
        
        try:
            # 编码并保存图片
            _, buffer = cv2.imencode(
                ".jpg", frame, [int(cv2.IMWRITE_JPEG_QUALITY), self.video_quality]
            )
            with open(snap_path, 'wb') as f:
                f.write(buffer)
            return snap_path
        except Exception as e:
            logger.error(f"[{stream_id}] 快照保存失败：{e}")
            if os.path.exists(snap_path):
                os.remove(snap_path)  # 清理失败的文件
            return ""
    
    def _send_alert_to_backend(self, payload: Dict):
        """发送警报数据到后端API"""
        try:
            logger.info(f"[{payload['camId']}] 发送警报到后端：{self.alert_api}")
            response = requests.post(
                self.alert_api,
                json=payload,
                timeout=10
            )
            
            if response.status_code in (200, 201):
                logger.info(f"[{payload['camId']}] 警报发送成功，响应：{response.text}")
            else:
                logger.error(
                    f"[{payload['camId']}] 警报发送失败，状态码：{response.status_code}，响应：{response.text}"
                )
        except requests.RequestException as e:
            logger.error(f"[{payload['camId']}] 警报发送异常：{e}")
        except Exception as e:
            logger.error(f"[{payload['camId']}] 警报处理异常：{e}")