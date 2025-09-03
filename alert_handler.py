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

class AlertHandler:
    """警报处理器：生成警报视频、封装数据并调用后端接口"""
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

        # 帧率和时长
        self.fps = fps
        self.duration = duration
        self.video_quality = video_quality

        self.alert_queue = queue.Queue(maxsize=20)
        self.processing_thread = None
        self.running = False
        
        # 创建保存目录
        os.makedirs(video_save_dir, exist_ok=True)
        os.makedirs(snap_save_dir, exist_ok=True)
    
    def start(self):
        """启动警报处理线程"""
        if self.running:
            return
        
        self.running = True
        self.processing_thread = threading.Thread(
            target=self._processing_loop, daemon=True
        )
        self.processing_thread.start()
    
    def stop(self):
        """停止警报处理线程"""
        self.running = False
        if self.processing_thread and self.processing_thread.is_alive():
            self.processing_thread.join(timeout=2.0)
        print("停止警报处理")
    
    def handle_alert(self, alert_data: Dict):
        """处理警报数据"""
        try:
            self.alert_queue.put(alert_data, block=False)
        except queue.Full:
            print("警报队列已满，丢弃警报")
    
    def _processing_loop(self):
        """警报处理循环"""
        while self.running:
            try:
                alert_data = self.alert_queue.get(timeout=1.0)
                self._process_alert(alert_data)
                self.alert_queue.task_done()
            except queue.Empty:
                continue
            except Exception as e:
                print(f"警报处理异常: {e}")
    
    def _process_alert(self, alert_data: Dict):
        """处理单个警报"""
        stream_id = alert_data["stream_id"]
        frame = alert_data["frame"]
        frame_buffer = alert_data["frame_buffer"]
        detection_result = alert_data["detection_result"]
        
        # 生成警报视频
        timestamp = int(time.time())
        video_path = self._generate_alert_video(stream_id, frame_buffer, timestamp)
        snap_path = self.snap_save_dir + f"{stream_id}_{self.alert_type}_{timestamp}.jpg"

        image_data = base64.b64decode(self._encode_frame_to_base64(frame))
        with open(snap_path, 'wb') as f:
            f.write(image_data)
        
        # TODO
        # 准备警报数据
        alert_payload = {
            "camId": stream_id,
            "strategy_id": self.algorithm_id,
            'file': {
                "imageUrl": snap_path,
                "videoUrl": video_path
            }
            
        }
        
        # 发送警报到后端
        print("发送警报成功")
        self._send_alert_to_backend(alert_payload)
    
    def _generate_alert_video(self, stream_id: str, frames: List[np.ndarray], timestamp) -> str:
        """生成警报视频"""
        if not frames:
            return ""
        
        # 取最近的几帧
        left_index = self.fps * self.duration
        frames_to_use = frames[-left_index:] if len(frames) > left_index else frames
        if not frames_to_use:
            return ""
        
        # 创建视频文件名
        video_filename = f"{stream_id}_{self.alert_type}_{timestamp}.mp4"
        video_path = os.path.join(self.video_save_dir, video_filename)
        
        # 写入视频
        height, width = frames_to_use[0].shape[:2]
        fourcc = cv2.VideoWriter_fourcc(*"mp4v")
        out = cv2.VideoWriter(video_path, fourcc, self.fps, (width, height))
        
        for frame in frames_to_use:
            out.write(frame)
        
        out.release()
        return video_path
    
    def _encode_frame_to_base64(self, frame: np.ndarray) -> str:
        """将帧编码为Base64字符串"""
        try:
            _, buffer = cv2.imencode(
                ".jpg", frame, [int(cv2.IMWRITE_JPEG_QUALITY), self.video_quality]
            )
            return base64.b64encode(buffer).decode("utf-8")
        except Exception as e:
            print(f"帧编码失败: {e}")
            return ""
    
    def _send_alert_to_backend(self, payload: Dict):
        """发送警报数据到后端API"""
        try:
            response = requests.post(
                self.alert_api,
                json=payload,
                timeout=10
            )
            if response.status_code in (200, 201):
                print(f"[{payload['stream_id']}] 警报发送成功")
            else:
                print(f"[{payload['stream_id']}] 警报发送失败: {response.status_code}")
        except Exception as e:
            print(f"[{payload['stream_id']}] 警报发送异常: {e}")