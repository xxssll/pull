# stream_updater.py
import threading
import time
import requests
import json
from typing import Dict, Callable, Optional
from logger import setup_logger

# 初始化日志
logger = setup_logger()

class StreamUpdater:
    """流更新器：定期从后端获取流配置并通知管理器"""
    def __init__(
        self,
        heartbeat_url: str,
        update_interval: int = 60,  # 配置更新间隔（秒）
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
        self.current_streams = {}  # 当前已知的流配置 {stream_id: {"url": ..., "enabled": ...}}
    
    def start(self, callback: Callable[[Dict, Dict], None]):
        """启动流更新线程"""
        if self.running:
            logger.warning("流更新器已在运行，无需重复启动")
            return
        
        self.update_callback = callback
        self.running = True
        self.update_thread = threading.Thread(target=self._update_loop, daemon=True)
        self.update_thread.start()
        logger.info("流更新器启动成功")
    
    def stop(self):
        """停止流更新线程"""
        self.running = False
        if self.update_thread and self.update_thread.is_alive():
            self.update_thread.join(timeout=2.0)
        logger.info("流更新器已停止")
    
    def _update_loop(self):
        """流更新循环：定期获取最新流配置"""
        while self.running:
            try:
                self._fetch_and_update_streams()
            except Exception as e:
                logger.error(f"流更新循环异常: {e}")
            
            # 等待下一个更新周期（检查是否已停止）
            for _ in range(self.update_interval):
                if not self.running:
                    break
                time.sleep(1)
        
        logger.info("流更新循环已结束")
    
    def _fetch_and_update_streams(self):
        """获取最新流配置并通知回调"""
        try:
            # 构建请求头
            req_headers = self.headers.copy()
            if self.auth_token:
                req_headers["Authorization"] = f"Bearer {self.auth_token}"
            
            # 发送心跳请求获取流配置
            logger.info(f"发送流配置请求到: {self.heartbeat_url}")
            response = requests.get(
                self.heartbeat_url,
                headers=req_headers,
                timeout=10
            )
            
            if response.status_code != 200:
                logger.error(f"流配置请求失败，状态码: {response.status_code}，响应: {response.text}")
                return
            
            # 解析响应（假设格式为 {"data": [{"camId": "...", "url": "...", ...}, ...]}）
            response_data = response.json()
            new_streams = {
                item['camId']: {
                    'url': item['url'],
                    'enabled': item.get('enabled', True)
                } 
                for item in response_data.get("data", [])
                if 'camId' in item and 'url' in item
            }
            
            # 找出新增和移除的流
            added_streams = {
                stream_id: config 
                for stream_id, config in new_streams.items() 
                if stream_id not in self.current_streams and config['enabled']
            }
            
            removed_streams = {
                stream_id: config 
                for stream_id, config in self.current_streams.items() 
                if stream_id not in new_streams or not new_streams[stream_id]['enabled']
            }
            
            # 更新当前流配置
            self.current_streams = new_streams
            
            # 通知回调（如果有变更）
            if self.update_callback and (added_streams or removed_streams):
                self.update_callback(added_streams, removed_streams)
            
            logger.info(f"流配置更新完成: 新增 {len(added_streams)} 个，移除 {len(removed_streams)} 个")
            
        except requests.RequestException as e:
            logger.error(f"流配置请求异常: {e}")
        except json.JSONDecodeError:
            logger.error("流配置响应解析失败（非JSON格式）")
        except Exception as e:
            logger.error(f"流配置处理异常: {e}")