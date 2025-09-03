# algorithm.py
import time
from typing import Dict
import numpy as np
from abc import ABC, abstractmethod
from ultralytics import YOLO

class Algorithm(ABC):
    """算法基类：定义统一接口"""
    @abstractmethod
    def init(self):
        """初始化算法资源"""
        pass
    
    @abstractmethod
    def detect(self, frame: np.ndarray) -> Dict:
        """
        执行检测
        返回: {
            "has_alert": bool,      # 是否触发警报
            "confidence": float,    # 置信度
            "extra": Dict           # 额外信息
        }
        """
        pass
    
    @abstractmethod
    def release(self):
        """释放算法资源"""
        pass


# TODO
class MyAlgorithm(Algorithm):
    """
        示例算法实现（实际使用时需替换为真实算法
        加载模型
    """
    def __init__(self):
        self.model = None

    def init(self, model_path):
        self.model = YOLO(model_path)
    
    def detect(self, frame: np.ndarray) -> Dict:
        """
            执行检测

            这里应该在frame上画框，也就是要对frame进行处理，如果牵扯到时序警报，自己适配检测流程，只对最后一帧的结果发送has_alert为True的返回值

            返回值：
                "has_alert": 处理的帧中是否有警报
                "confidence": 置信度
                "extra": {
                    "detection_boxes": [[100, 100, 200, 200]] if has_alert else [],
                    "timestamp": int(time.time())
                }
        """
        # 实际代码: 使用self.model执行检测
        model = self.model
        results = model(
            source=frame,  # 图像文件
            # source='path/to/video.mp4',  # 视频文件
            # source='https://ultralytics.com/images/bus.jpg',  # 网络 URL
            # source=0,  # 摄像头设备 ID
            save=True,  # 保存推理结果
            conf=0.5,  # 置信度阈值
            iou=0.7,  # NMS IoU 阈值
            device=0,  # 使用 GPU (0) 或 CPU (-1)
            classes=[0],  # 只检测特定类别（如 0:人, 2:汽车, 5:公交车）
        )

        num = 0
        # 处理推理结果
        for r in results:
            boxes = r.boxes  # 边界框信息 (xyxy, conf, cls)
            masks = r.masks  # 分割掩码信息（如果是分割模型）
            probs = r.probs  # 分类概率（如果是分类模型）
            
            # 示例：获取边界框坐标和类别
            for box in boxes:
                xyxy = box.xyxy[0].cpu().numpy()  # 边界框坐标 [x1, y1, x2, y2]
                conf = box.conf[0].cpu().numpy()  # 置信度
                cls = int(box.cls[0].cpu().numpy())  # 类别索引
                if cls == 0:
                    num += 1
                print(f"检测到: {model.names[cls]}, 置信度: {conf:.2f}, 坐标: {xyxy}")

        has_alert = num > 0
        print(f"检测到{num}个人")
        return {
            "has_alert": has_alert, # 是否有警报
        }
    
    def release(self):
        """释放算法资源"""
        print("算法资源释放中...")
        del self.model