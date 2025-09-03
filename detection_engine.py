# detection_engine.py
import threading
import queue
import time
import numpy as np
from typing import Dict, List, Callable, Optional

class DetectionThread(threading.Thread):
    """检测线程：处理单个摄像头的帧并执行算法检测"""
    def __init__(
        self,
        stream_id: str,
        algorithm,
        frame_buffer_size: int = 10,  # 10秒视频缓冲
        alert_callback: Callable[[Dict], None] = None
    ):
        super().__init__(daemon=True)
        self.stream_id = stream_id
        self.algorithm = algorithm
        self.frame_buffer_size = frame_buffer_size
        self.alert_callback = alert_callback
        self.running = False
        self.stop_event = threading.Event()
        self.frame_queue = queue.Queue(maxsize=5)  # 帧队列
        self.frame_buffer = []  # 帧缓冲区
    
    def run(self):
        """检测循环：从队列获取帧，执行算法检测"""
        print("检测线程开启")
        self.running = True
        self.stop_event.clear()
        
        while not self.stop_event.is_set():
            try:
                # 获取最新帧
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
                continue
            except Exception as e:
                print(f"[{self.stream_id}] 检测异常: {e}")
                time.sleep(0.1)
        print("检测线程结束")
        self.running = False
    
    def stop(self):
        """停止检测线程"""
        self.stop_event.set()
        if self.is_alive():
            self.join(timeout=2.0)
            print("停止检测线程")
        print("停止检测线程")
        
    
    def enqueue_frame(self, stream_id: str, frame: np.ndarray):
        """将帧加入处理队列"""
        try:
            # 保持队列最新状态，丢弃旧帧
            while self.frame_queue.qsize() >= self.frame_queue.maxsize:
                self.frame_queue.get_nowait()
            self.frame_queue.put_nowait((stream_id, frame))
        except queue.Empty:
            pass
        except Exception as e:
            print(f"[{self.stream_id}] 帧入队失败: {e}")
    
    def _update_frame_buffer(self, frame: np.ndarray):
        """更新帧缓冲区，保持固定大小"""
        self.frame_buffer.append(frame)
        if len(self.frame_buffer) > self.frame_buffer_size:
            self.frame_buffer = self.frame_buffer[-self.frame_buffer_size:]
    
    def _trigger_alert(self, frame: np.ndarray, result: Dict):
        """触发警报并调用回调"""
        if self.alert_callback:
            alert_data = {
                "stream_id": self.stream_id,
                "frame": frame,
                "frame_buffer": self.frame_buffer.copy(),
                "detection_result": result
            }
            self.alert_callback(alert_data)

class DetectionEngine:
    """检测引擎：管理多个检测线程与算法资源"""
    def __init__(self, algorithm, alert_callback: Callable[[Dict], None] = None):
        self.algorithm = algorithm
        self.alert_callback = alert_callback
        self.detection_threads = {}  # {stream_id: DetectionThread}
        self.lock = threading.RLock()
    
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
    
    def remove_stream(self, stream_id: str):
        """移除指定流ID的检测线程"""
        with self.lock:
            print("移除某个流检测")
            if stream_id in self.detection_threads:
                self.detection_threads[stream_id].stop()
                del self.detection_threads[stream_id]
    
    def process_frame(self, stream_id: str, frame: np.ndarray):
        """处理帧：将帧发送到对应流的检测线程"""
        with self.lock:
            if stream_id in self.detection_threads:
                self.detection_threads[stream_id].enqueue_frame(stream_id, frame)
            else:
                print(f"[{stream_id}] 检测线程不存在")
    
    def stop_all(self):
        """停止所有检测线程"""
        print("准备停止检测")
        with self.lock:
            for stream_id in list(self.detection_threads.keys()):
                self.remove_stream(stream_id)
        print("停止检测")

    def _on_alert(self, alert_data: Dict):
        """警报回调：转发警报数据"""
        if self.alert_callback:
            try:
                self.alert_callback(alert_data)
            except Exception as e:
                print(f"警报处理异常: {e}")