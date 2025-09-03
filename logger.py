# logger.py
import logging
import os
from logging.handlers import RotatingFileHandler

def setup_logger(name: str = "detection_system", log_dir: str = "logs") -> logging.Logger:
    """配置日志系统，同时输出到控制台和文件"""
    # 创建日志目录
    os.makedirs(log_dir, exist_ok=True)
    log_file = os.path.join(log_dir, "system.log")
    
    # 初始化 logger
    logger = logging.getLogger(name)
    logger.setLevel(logging.INFO)  # 日志级别：DEBUG < INFO < WARNING < ERROR < CRITICAL
    
    # 避免重复添加处理器
    if logger.handlers:
        return logger
    
    # 日志格式：时间 - 名称 - 级别 - 消息
    formatter = logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    # 文件处理器（日志轮转，最大10MB，保留5个备份）
    file_handler = RotatingFileHandler(
        log_file,
        maxBytes=10*1024*1024,  # 10MB
        backupCount=5,
        encoding='utf-8'
    )
    file_handler.setFormatter(formatter)
    file_handler.setLevel(logging.INFO)  # 文件输出INFO及以上级别
    
    # 控制台处理器
    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)
    console_handler.setLevel(logging.INFO)  # 控制台输出INFO及以上级别
    
    # 添加处理器
    logger.addHandler(file_handler)
    logger.addHandler(console_handler)
    
    return logger