# algorithm.py
import time
from typing import Dict, List
import numpy as np
from abc import ABC, abstractmethod
from ultralytics import YOLO
from logger import setup_logger

# 初始化日志
logger = setup_logger()

class Algorithm(ABC):
    """算法基类：定义统一接口"""
    @abstractmethod
    def init(self, **kwargs):
        """初始化算法资源"""
        pass
    
    @abstractmethod
    def detect(self, frame: np.ndarray) -> Dict:
        """
        执行检测
        返回: {
            "has_alert": bool,      # 是否触发警报
            "confidence": float,    # 置信度
            "extra": Dict           # 额外信息（如检测框、时间戳）
        }
        """
        pass
    
    @abstractmethod
    def release(self):
        """释放算法资源"""
        pass


class MyAlgorithm(Algorithm):
    """YOLOv8检测算法实现"""
    def __init__(self):
        self.model = None
        self.confidence = 0.5  # 默认置信度
        self.iou = 0.7         # 默认IOU
        self.device = 0        # 默认设备
        self.classes = [0]     # 默认检测类别（人）

    def init(self,** kwargs):
        """初始化模型及参数"""
        self.model_path = kwargs.get("model_path")
        self.confidence = kwargs.get("confidence", self.confidence)
        self.iou = kwargs.get("iou", self.iou)
        self.device = kwargs.get("device", self.device)
        self.classes = kwargs.get("classes", self.classes)
        
        if not self.model_path:
            raise ValueError("模型路径不能为空")
        
        try:
            self.model = YOLO(self.model_path)
            logger.info(f"模型加载成功：{self.model_path}")
        except Exception as e:
            logger.error(f"模型加载失败：{e}")
            raise
    
    def detect(self, frame: np.ndarray) -> Dict:
        """执行检测并返回结果"""
        if self.model is None:
            logger.error("模型未初始化，无法执行检测")
            return {"has_alert": False, "confidence": 0.0, "extra": {}}
        
        try:
            # 执行推理
            results = self.model(
                source=frame,
                conf=self.confidence,
                iou=self.iou,
                device=self.device,
                classes=self.classes,
                verbose=False  # 关闭详细输出
            )
            
            detection_boxes = []
            max_confidence = 0.0
            person_count = 0
            
            # 解析结果
            for r in results:
                boxes = r.boxes
                for box in boxes:
                    xyxy = box.xyxy[0].cpu().numpy().tolist()  # 边界框坐标 [x1, y1, x2, y2]
                    conf = float(box.conf[0].cpu().numpy())    # 置信度
                    cls = int(box.cls[0].cpu().numpy())        # 类别索引
                    
                    detection_boxes.append({
                        "box": xyxy,
                        "confidence": conf,
                        "class": cls
                    })
                    
                    if cls == 0:  # 检测到"人"
                        person_count += 1
                        if conf > max_confidence:
                            max_confidence = conf
            
            # 判断是否触发警报（检测到至少1个人）
            has_alert = person_count > 0
            logger.debug(f"检测结果：{person_count}人，是否警报：{has_alert}")
            
            return {
                "has_alert": has_alert,
                "confidence": max_confidence,
                "extra": {
                    "detection_boxes": detection_boxes,
                    "timestamp": int(time.time()),
                    "person_count": person_count
                }
            }
        
        except Exception as e:
            logger.error(f"检测过程异常：{e}")
            return {"has_alert": False, "confidence": 0.0, "extra": {}}
    
    def release(self):
        """释放算法资源"""
        if self.model:
            try:
                del self.model
                logger.info("算法模型资源已释放")
            except Exception as e:
                logger.error(f"模型释放异常：{e}")