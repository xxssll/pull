# main.py
from typing import Dict
from stream_manager import StreamManager
from detection_engine import DetectionEngine
from alert_handler import AlertHandler
from algorithm import MyAlgorithm
from stream_updater import StreamUpdater
from config_loader import load_config
from logger import setup_logger
import time

# 初始化日志
logger = setup_logger()

def main():
    # 加载配置
    config = load_config()
    
    # 初始化算法
    algorithm = MyAlgorithm()
    try:
        algorithm.init(
            model_path=config["model_path"],
            confidence=config["confidence"],
            iou=config["iou"],
            device=config["device"],
            classes=config["classes"]
        )
        logger.info("算法初始化成功")
    except Exception as e:
        logger.error(f"算法初始化失败：{e}")
        return
    
    # 初始化警报处理器
    alert_handler = AlertHandler(
        alert_api=config["alert_api"],
        algorithm_id=config["algorithm_id"],
        alert_type=config["algorithm"],
        fps=config["fps"],
        duration=config["duration"],
        video_quality=config["quality"],
        video_save_dir=config["alerts_videos"],
        snap_save_dir=config["alerts_snapshots"]
    )
    alert_handler.start()
    logger.info("警报处理器启动成功")
    
    # 初始化检测引擎
    detection_engine = DetectionEngine(
        algorithm=algorithm,
        alert_callback=alert_handler.handle_alert
    )
    logger.info("检测引擎初始化成功")
    
    # 初始化流管理器
    stream_manager = StreamManager(
        frame_callback=detection_engine.process_frame
    )
    logger.info("流管理器初始化成功")
    
    # 初始化流更新器
    stream_updater = StreamUpdater(
        heartbeat_url=config["heartbeat_url"],
        update_interval=config["update_interval"]
    )
    logger.info("流更新器初始化成功")
    
    # 定义流更新回调
    def stream_update_callback(added_streams: Dict, removed_streams: Dict):
        # 更新流管理器
        stream_manager.update_streams(added_streams, removed_streams)
        
        # 更新检测引擎
        for stream_id in added_streams:
            detection_engine.add_stream(stream_id)
            logger.info(f"为流 {stream_id} 添加检测线程")
        
        for stream_id in removed_streams:
            detection_engine.remove_stream(stream_id)
            logger.info(f"移除流 {stream_id} 的检测线程")
    
    # 启动流更新器
    stream_updater.start(stream_update_callback)
    logger.info("流更新器启动成功")
    
    logger.info("系统已启动，按Ctrl+C退出...")
    
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        logger.info("检测到退出信号，系统正在关闭...")
    finally:
        # 资源释放（按顺序）
        stream_updater.stop()
        stream_manager.stop_all_streams()
        detection_engine.stop_all()
        alert_handler.stop()
        algorithm.release()
        
        logger.info("系统已安全关闭")

if __name__ == "__main__":
    main()