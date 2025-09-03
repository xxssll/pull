FPS = 1
DURATION = 10
QUALITY= 80

ALGORITHM = "高空侵限"
ALGORITHM_ID = "MB-20250428-0001"
MODEL_PATH = ".\yolov8n.pt"

# 算法配置，需要自己配置
CONFIDENCE = 0.8
IOU = 0.7
DEVICE = 0
CLASSES = [0]

UPDATE_INTERVAL = 60

HEARTBEAT_URL = "http://backend-api/heartbeat"
ALERT_API = "http://backend-api/alerts"

ALERTS_ROOT = "D:\Desktop\stream_module\\alerts"
ALERTS_SNPAS = ALERTS_ROOT + '/' + ALGORITHM + '/snapshots/'
ALERTS_VIDEOS = ALERTS_ROOT + '/' + ALGORITHM + '/videos/'


