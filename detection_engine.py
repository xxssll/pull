# detection_engine.py
import threading
import queue
import time
import numpy as np
from typing import Dict, List, Callable, Optional
from logger import setup_logger

# 初始化日志
logger = setup_logger()

class DetectionThread(threading.Thread):
    """检测线程：处理单个摄像头的帧并执行算法检测"""
    def __init__(
        self,
        stream_id: str,
        algorithm,
        frame_buffer_size: int = 10,  # 帧缓冲区大小（默认10帧）
        alert_callback: Callable[[Dict], None] = None
    ):
        super().__init__(daemon=True)
        self.stream_id = stream_id
        self.algorithm = algorithm
        self.frame_buffer_size = frame_buffer_size
        self.alert_callback = alert_callback
        self.running = False
        self.stop_event = threading.Event()
        self.frame_queue = queue.Queue(maxsize=5)  # 帧队列（最多缓存5帧）
        self.frame_buffer = []  # 帧缓冲区（用于生成警报视频）
    
    def run(self):
        """检测循环：从队列获取帧，执行算法检测"""
        logger.info(f"[{self.stream_id}] 检测线程启动")
        self.running = True
        self.stop_event.clear()
        
        while not self.stop_event.is_set():
            try:
                # 获取最新帧（超时1秒）
                stream_id, frame = self.frame_queue.get(timeout=1.0)
                
                # 执行算法检测
                result = self.algorithm.detect(frame)

                # 更新帧缓冲区
                self._update_frame_buffer(frame)
                
                # 检查是否触发警报
                if result.get("has_alert", False):
                    self._trigger_alert(frame, result)
                
                self.frame_queue.task_done()
            except queue.Empty:
                continue  # 队列空时继续等待
            except Exception as e:
                logger.error(f"[{self.stream_id}] 检测异常: {e}")
                time.sleep(0.1)
        
        logger.info(f"[{self.stream_id}] 检测线程结束")
        self.running = False
    
    def stop(self):
        """停止检测线程"""
        self.stop_event.set()
        if self.is_alive():
            self.join(timeout=2.0)
        logger.info(f"[{self.stream_id}] 检测线程已停止")
    
    def enqueue_frame(self, stream_id: str, frame: np.ndarray):
        """将帧加入处理队列（丢弃旧帧以保持队列最新）"""
        try:
            # 队列满时移除最旧帧
            while self.frame_queue.qsize() >= self.frame_queue.maxsize:
                self.frame_queue.get_nowait()
            self.frame_queue.put_nowait((stream_id, frame))
        except queue.Empty:
            pass  # 理论上不会发生
        except Exception as e:
            logger.error(f"[{self.stream_id}] 帧入队失败: {e}")
    
    def _update_frame_buffer(self, frame: np.ndarray):
        """更新帧缓冲区，保持固定大小"""
        self.frame_buffer.append(frame)
        if len(self.frame_buffer) > self.frame_buffer_size:
            self.frame_buffer = self.frame_buffer[-self.frame_buffer_size:]  # 保留最新帧
    
    def _trigger_alert(self, frame: np.ndarray, result: Dict):
        """触发警报并调用回调"""
        if self.alert_callback:
            alert_data = {
                "stream_id": self.stream_id,
                "frame": frame,
                "frame_buffer": self.frame_buffer.copy(),  # 复制缓冲区避免线程安全问题
                "detection_result": result
            }
            self.alert_callback(alert_data)


class DetectionEngine:
    """检测引擎：管理多个检测线程与算法资源"""
    def __init__(self, algorithm, alert_callback: Callable[[Dict], None] = None):
        self.algorithm = algorithm
        self.alert_callback = alert_callback
        self.detection_threads = {}  # {stream_id: DetectionThread}
        self.lock = threading.RLock()  # 可重入锁，支持嵌套锁定
    
    def add_stream(self, stream_id: str):
        """为指定流ID添加检测线程"""
        with self.lock:
            if stream_id not in self.detection_threads:
                thread = DetectionThread(
                    stream_id,
                    self.algorithm,
                    alert_callback=self._on_alert
                )
                self.detection_threads[stream_id] = thread
                thread.start()
                logger.info(f"已添加流 {stream_id} 的检测线程")
    
    def remove_stream(self, stream_id: str):
        """移除指定流ID的检测线程"""
        with self.lock:
            if stream_id in self.detection_threads:
                self.detection_threads[stream_id].stop()
                del self.detection_threads[stream_id]
                logger.info(f"已移除流 {stream_id} 的检测线程")
    
    def process_frame(self, stream_id: str, frame: np.ndarray):
        """处理帧：将帧发送到对应流的检测线程"""
        with self.lock:
            if stream_id in self.detection_threads:
                self.detection_threads[stream_id].enqueue_frame(stream_id, frame)
            else:
                logger.warning(f"[{stream_id}] 检测线程不存在，无法处理帧")
    
    def stop_all(self):
        """停止所有检测线程"""
        logger.info("开始停止所有检测线程")
        with self.lock:
            for stream_id in list(self.detection_threads.keys()):
                self.remove_stream(stream_id)
        logger.info("所有检测线程已停止")

    def _on_alert(self, alert_data: Dict):
        """警报回调：转发警报数据到上层"""
        if self.alert_callback:
            try:
                self.alert_callback(alert_data)
            except Exception as e:
                logger.error(f"警报回调处理异常: {e}")