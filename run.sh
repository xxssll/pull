#!/bin/bash
# 构建镜像
docker build -t detection-system:latest .

# 运行容器（挂载宿主机目录到容器）
docker run -d \
  --name detection-system \
  --network=host \
  -v /home/media/data:/app/alerts \  # 警报媒体文件映射
  -v /home/media/logs:/app/logs \    # 日志文件映射
  detection-system:latest

# 查看日志
docker logs -f detection-system