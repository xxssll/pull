# stream_manager.py
import cv2
import threading
import time
import numpy as np
from typing import Dict, Callable, Optional

class StreamInstance:
    """单个流实例：负责拉流与重连机制"""
    def __init__(self, stream_id: str, stream_url: str, frame_callback: Callable):
        self.stream_id = stream_id
        self.stream_url = stream_url
        self.frame_callback = frame_callback
        self.cap = None
        self.is_running = False
        self.thread = None
        self.stop_event = threading.Event()
    
    def start(self):
        """启动拉流线程"""
        if self.is_running:
            return
        
        self.is_running = True
        self.stop_event.clear()
        self.thread = threading.Thread(target=self._capture_loop, daemon=True)
        self.thread.start()
    
    def stop(self):
        """停止拉流并释放资源"""
        self.is_running = False
        self.stop_event.set()
        if self.thread:
            self.thread.join(timeout=2.0)
            print("拉流循环结束")
        
        if self.cap and self.cap.isOpened():
            self.cap.release()
            self.cap = None
        print("停止某个流")
    
    def _capture_loop(self):
        """拉流循环：持续获取帧并处理断流重连"""
        print("开启拉流循环")
        while not self.stop_event.is_set():
            try:
                # 初始化或重连摄像头
                if not self.cap or not self.cap.isOpened():
                    self.cap = cv2.VideoCapture(self.stream_url)
                    if not self.cap.isOpened():
                        print(f"[{self.stream_id}] 流打开失败: {self.stream_url}，1秒后重试")
                        time.sleep(1.0)
                        continue
                print("流打开成功")
                # 读取帧
                ret, frame = self.cap.read()
                if not ret:
                    print(f"[{self.stream_id}] 流读取失败，尝试重连...")
                    self.cap.release()
                    self.cap = None
                    time.sleep(1.0)
                    continue
                
                # 分发帧
                self.frame_callback(self.stream_id, frame)
                time.sleep(0.9)  # 约1fps
            except Exception as e:
                print(f"[{self.stream_id}] 拉流异常: {e}，500ms后重试")
                time.sleep(0.5)
        print("拉流循环结束")

class StreamManager:
    """流管理器：负责多摄像头拉流与帧分发"""
    def __init__(self, frame_callback: Callable = None):
        self.streams = {}  # {stream_id: StreamInstance}
        self.frame_callback = frame_callback
        self.lock = threading.Lock()
    
    def add_stream(self, stream_id: str, stream_url: str):
        """添加新摄像头流"""
        with self.lock:
            if stream_id not in self.streams:
                stream_instance = StreamInstance(
                    stream_id, stream_url, self._dispatch_frame
                )
                self.streams[stream_id] = stream_instance
                stream_instance.start()
    
    def remove_stream(self, stream_id: str):
        """移除摄像头流并释放资源"""
        with self.lock:
            if stream_id in self.streams:
                self.streams[stream_id].stop()
                del self.streams[stream_id]
    
    def start_all_streams(self):
        """启动所有摄像头流"""
        with self.lock:
            for stream_id, stream in self.streams.items():
                if not stream.is_running:
                    stream.start()
    
    def stop_all_streams(self):
        """停止所有流并释放资源"""
        with self.lock:
            for stream_id, stream in self.streams.items():
                stream.stop()
            self.streams = {}
        print("已停止所有流")
    
    def _dispatch_frame(self, stream_id: str, frame: np.ndarray):
        """分发帧到回调函数"""
        if self.frame_callback:
            try:
                self.frame_callback(stream_id, frame.copy())
            except Exception as e:
                print(f"[{stream_id}] 帧分发异常: {e}")
    
    def update_streams(self, added_streams: Dict, removed_streams: Dict):
        """更新流配置：添加新流，移除旧流"""
        # 添加新流
        for stream_id, config in added_streams.items():
            stream_url = config.get("url")
            if stream_url:
                self.add_stream(stream_id, stream_url)
                print(f"添加新流: {stream_id}")
            else:
                print(f"无效的流配置: {stream_id}，缺少URL")
        
        # 移除旧流
        for stream_id in removed_streams:
            self.remove_stream(stream_id)
            print(f"移除流: {stream_id}")
