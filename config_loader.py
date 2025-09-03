# config_loader.py
import yaml
from typing import Dict
from logger import setup_logger

# 初始化日志
logger = setup_logger()

def load_config(config_path: str = "config.yaml") -> Dict:
    """加载YAML配置文件并返回配置字典"""
    try:
        with open(config_path, 'r', encoding='utf-8') as f:
            config = yaml.safe_load(f)
        
        # 补充衍生路径（基于alerts_root）
        algorithm_name = config["algorithm"]
        config["alerts_snapshots"] = f"{config['alerts_root']}/{algorithm_name}/snapshots/"
        config["alerts_videos"] = f"{config['alerts_root']}/{algorithm_name}/videos/"
        
        logger.info(f"配置文件加载成功：{config_path}")
        return config
    except FileNotFoundError:
        logger.error(f"配置文件不存在：{config_path}")
        raise
    except yaml.YAMLError as e:
        logger.error(f"YAML格式错误：{str(e)}")
        raise
    except Exception as e:
        logger.error(f"配置加载失败：{str(e)}")
        raise