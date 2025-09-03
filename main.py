# main.py
from typing import Dict
from stream_manager import StreamManager
from detection_engine import DetectionEngine
from alert_handler import AlertHandler
from algorithm import MyAlgorithm
from stream_updater import StreamUpdater
import time
from config import *

def main():
    
    # 初始化算法
    algorithm = MyAlgorithm()
    algorithm.init(MODEL_PATH)
    
    # 初始化警报处理器
    alert_handler = AlertHandler(
        alert_api=ALERT_API,
        algorithm_id=ALGORITHM_ID,
        alert_type=ALGORITHM,
        fps=FPS,
        duration=DURATION,
        video_quality=QUALITY,
        video_save_dir=ALERTS_VIDEOS,
        snap_save_dir=ALERTS_SNPAS
    )
    alert_handler.start()
    
    # 初始化检测引擎
    detection_engine = DetectionEngine(
        algorithm=algorithm,
        alert_callback=alert_handler.handle_alert
    )
    
    # 初始化流管理器
    stream_manager = StreamManager(
        frame_callback=detection_engine.process_frame
    )
    
    # 初始化流更新器
    stream_updater = StreamUpdater(
        heartbeat_url=HEARTBEAT_URL,
        update_interval=UPDATE_INTERVAL
    )
    
    # 定义流更新回调
    def stream_update_callback(added_streams: Dict, removed_streams: Dict):
        # 更新流管理器
        stream_manager.update_streams(added_streams, removed_streams)
        
        # 更新检测引擎
        for stream_id in added_streams:
            detection_engine.add_stream(stream_id)
        
        for stream_id in removed_streams:
            detection_engine.remove_stream(stream_id)
    
    # 启动流更新器
    stream_updater.start(stream_update_callback)
    
    print("系统已启动，按Ctrl+C退出...")
    
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("系统正在关闭...")
    finally:
        # 资源释放（按顺序）
        stream_updater.stop()
        stream_manager.stop_all_streams()
        detection_engine.stop_all()
        alert_handler.stop()
        algorithm.release()
        
        print("系统已安全关闭")

if __name__ == "__main__":
    main()