# stream_updater.py
import threading
import time
import requests
import json
from typing import Dict, List, Callable, Optional

class StreamUpdater:
    """流更新器：定期从后端获取流配置并通知管理器"""
    def __init__(
        self,
        heartbeat_url: str,
        update_interval: int = 60,  # 秒
        auth_token: str = None,
        headers: Dict = None
    ):
        self.heartbeat_url = heartbeat_url
        self.update_interval = update_interval
        self.auth_token = auth_token
        self.headers = headers or {}
        self.running = False
        self.update_thread = None
        self.update_callback = None
        self.current_streams = {}  # 当前已知的流配置
    
    def start(self, callback: Callable[[Dict, Dict], None]):
        """启动流更新线程"""
        self.update_callback = callback
        self.running = True
        self.update_thread = threading.Thread(target=self._update_loop, daemon=True)
        self.update_thread.start()
    
    def stop(self):
        """停止流更新线程"""
        self.running = False
        if self.update_thread and self.update_thread.is_alive():
            self.update_thread.join(timeout=2.0)

        print("停止流更新")
    
    def _update_loop(self):
        """流更新循环：定期获取最新流配置"""
        while self.running:
            try:
                self._fetch_and_update_streams()
            except Exception as e:
                print(f"流更新异常: {e}")
                
            self.running = False
            # 等待下一个更新周期
            time.sleep(self.update_interval)
    
    def _fetch_and_update_streams(self):
        """获取最新流配置并通知回调"""
        try:
            # 设置请求头
            req_headers = self.headers.copy()
            if self.auth_token:
                req_headers["Authorization"] = f"Bearer {self.auth_token}"
            
            # 发送心跳请求
            response = requests.get(
                self.heartbeat_url,
                headers=req_headers,
                timeout=10
            )
            
            if response.status_code != 200:
                print(f"心跳请求失败，状态码: {response.status_code}")
                return
            
            # 解析响应
            new_streams = {item['camId']: {'url':item['url'], "enabled": True} for item in response.json().get("data", [])}
            
            
            # 找出新增和移除的流
            added_streams = {
                stream_id: config 
                for stream_id, config in new_streams.items() 
                if stream_id not in self.current_streams
            }
            
            removed_streams = {
                stream_id: config 
                for stream_id, config in self.current_streams.items() 
                if stream_id not in new_streams
            }
            
            # 更新当前流配置
            self.current_streams = new_streams
            
            # 通知回调（如果有）

            # XXX
            # 此added_streams 是测试用
            # added_streams = {
            #     "1": {"url": "rtsp://127.0.0.1:554/video1", "enabled": True}
            # }

            removed_streams = []
            if self.update_callback and (added_streams or removed_streams):
                self.update_callback(added_streams, removed_streams)
            
            print(f"流配置更新完成: 新增 {len(added_streams)}, 移除 {len(removed_streams)}")
            
        except Exception as e:
            print(f"获取流配置异常: {e}")