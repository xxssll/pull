# stream_manager.py
import cv2
import threading
import time
import numpy as np
from typing import Dict, Callable, Optional
from logger import setup_logger

# 初始化日志
logger = setup_logger()

class StreamInstance:
    """单个流实例：负责拉流与重连机制"""
    def __init__(self, stream_id: str, stream_url: str, frame_callback: Callable):
        self.stream_id = stream_id
        self.stream_url = stream_url
        self.frame_callback = frame_callback
        self.cap = None  # OpenCV视频捕获对象
        self.is_running = False
        self.thread = None
        self.stop_event = threading.Event()
    
    def start(self):
        """启动拉流线程"""
        if self.is_running:
            logger.warning(f"[{self.stream_id}] 流已在运行，无需重复启动")
            return
        
        self.is_running = True
        self.stop_event.clear()
        self.thread = threading.Thread(target=self._capture_loop, daemon=True)
        self.thread.start()
        logger.info(f"[{self.stream_id}] 拉流线程启动，URL: {self.stream_url}")
    
    def stop(self):
        """停止拉流并释放资源"""
        self.is_running = False
        self.stop_event.set()
        if self.thread and self.thread.is_alive():
            self.thread.join(timeout=2.0)
        
        if self.cap and self.cap.isOpened():
            self.cap.release()
            self.cap = None
        logger.info(f"[{self.stream_id}] 流已停止")
    
    def _capture_loop(self):
        """拉流循环：持续获取帧并处理断流重连"""
        while not self.stop_event.is_set():
            try:
                # 初始化或重连摄像头
                if not self.cap or not self.cap.isOpened():
                    self.cap = cv2.VideoCapture(self.stream_url)
                    if not self.cap.isOpened():
                        logger.error(f"[{self.stream_id}] 流打开失败，URL: {self.stream_url}，1秒后重试")
                        time.sleep(1.0)
                        continue
                    logger.info(f"[{self.stream_id}] 流打开成功，开始拉取帧")
                
                # 读取帧
                ret, frame = self.cap.read()
                if not ret:
                    logger.error(f"[{self.stream_id}] 帧读取失败，尝试重连...")
                    self.cap.release()
                    self.cap = None
                    time.sleep(1.0)
                    continue
                
                # 分发帧（按配置的帧率控制速度）
                self.frame_callback(self.stream_id, frame)
                time.sleep(1.0 / 10)  # 控制拉流频率（约10fps，实际处理由detection_engine控制）
                
            except Exception as e:
                logger.error(f"[{self.stream_id}] 拉流异常: {e}，500ms后重试")
                time.sleep(0.5)
        
        logger.info(f"[{self.stream_id}] 拉流循环结束")


class StreamManager:
    """流管理器：负责多摄像头拉流与帧分发"""
    def __init__(self, frame_callback: Callable = None):
        self.streams = {}  # {stream_id: StreamInstance}
        self.frame_callback = frame_callback
        self.lock = threading.Lock()  # 线程安全锁
    
    def add_stream(self, stream_id: str, stream_url: str):
        """添加新摄像头流"""
        with self.lock:
            if stream_id not in self.streams:
                stream_instance = StreamInstance(
                    stream_id, stream_url, self._dispatch_frame
                )
                self.streams[stream_id] = stream_instance
                stream_instance.start()
            else:
                logger.warning(f"[{stream_id}] 流已存在，无需重复添加")
    
    def remove_stream(self, stream_id: str):
        """移除摄像头流并释放资源"""
        with self.lock:
            if stream_id in self.streams:
                self.streams[stream_id].stop()
                del self.streams[stream_id]
                logger.info(f"[{stream_id}] 流已从管理器中移除")
            else:
                logger.warning(f"[{stream_id}] 流不存在，无法移除")
    
    def start_all_streams(self):
        """启动所有摄像头流"""
        with self.lock:
            for stream_id, stream in self.streams.items():
                if not stream.is_running:
                    stream.start()
        logger.info("所有流启动命令已发送")
    
    def stop_all_streams(self):
        """停止所有流并释放资源"""
        with self.lock:
            for stream_id, stream in self.streams.items():
                stream.stop()
            self.streams = {}
        logger.info("所有流已停止并从管理器中清除")
    
    def _dispatch_frame(self, stream_id: str, frame: np.ndarray):
        """分发帧到回调函数（检测引擎）"""
        if self.frame_callback:
            try:
                self.frame_callback(stream_id, frame.copy())  # 复制帧避免线程安全问题
            except Exception as e:
                logger.error(f"[{stream_id}] 帧分发异常: {e}")
    
    def update_streams(self, added_streams: Dict, removed_streams: Dict):
        """更新流配置：添加新流，移除旧流"""
        # 添加新流
        for stream_id, config in added_streams.items():
            stream_url = config.get("url")
            if stream_url:
                self.add_stream(stream_id, stream_url)
                logger.info(f"已添加新流: {stream_id}，URL: {stream_url}")
            else:
                logger.error(f"无效的流配置: {stream_id}，缺少URL")
        
        # 移除旧流
        for stream_id in removed_streams:
            self.remove_stream(stream_id)
            logger.info(f"已移除流: {stream_id}")