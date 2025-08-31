#!/bin/bash
set -e  # 当命令出错时退出脚本

# 定义变量
IMAGE_NAME="agents_workflow"
IMAGE_TAG="1.0"
CONTAINER_NAME="agents_container"
PORT_MAPPING="8000:8000"
# 环境变量配置
ENV_VARS=(
  "ENV_NAME=value"
  "DB_HOST=localhost"
  "DB_PORT=5432"
)
# 数据卷挂载配置
VOLUME_MAPPINGS=(
  "/host/path:/container/path"
  "/host/data:/container/data"
)

# 显示帮助信息
show_help() {
  echo "用法: $0 [选项]"
  echo "选项:"
  echo "  deploy   - 执行完整部署流程（默认）"
  echo "  restart  - 仅重启容器"
  echo "  help     - 显示帮助信息"
  exit 1
}

# 构建镜像函数
build_image() {
  echo "=== 开始构建镜像 $IMAGE_NAME:$IMAGE_TAG ==="
  docker build -t $IMAGE_NAME:$IMAGE_TAG .
}

# 停止并移除容器函数
remove_container() {
  if [ "$(docker ps -q -f name=$CONTAINER_NAME)" ]; then
    echo "=== 停止运行中的容器 $CONTAINER_NAME ==="
    docker stop $CONTAINER_NAME
  fi

  if [ "$(docker ps -aq -f name=$CONTAINER_NAME)" ]; then
    echo "=== 移除已停止的容器 $CONTAINER_NAME ==="
    docker rm $CONTAINER_NAME
  fi
}

# 启动容器函数
start_container() {
  echo "=== 启动新容器 $CONTAINER_NAME ==="

  # 构建环境变量参数
  env_args=""
  for env in "${ENV_VARS[@]}"; do
    env_args+=" -e $env"
  done

  # 构建数据卷参数
  volume_args=""
  for volume in "${VOLUME_MAPPINGS[@]}"; do
    volume_args+=" -v $volume"
  done

  # 启动容器，添加--restart always实现开机自启动
  eval "docker run -d \
    -p $PORT_MAPPING \
    $env_args \
    $volume_args \
    --restart always \
    --name $CONTAINER_NAME \
    $IMAGE_NAME:$IMAGE_TAG"
}

# 重启容器函数
restart_container() {
  if [ "$(docker ps -q -f name=$CONTAINER_NAME)" ]; then
    echo "=== 重启运行中的容器 $CONTAINER_NAME ==="
    docker restart $CONTAINER_NAME
  else
    echo "=== 容器 $CONTAINER_NAME 未在运行，尝试启动 ==="
    start_container
  fi
}

# 主流程
main() {
  case "$1" in
    restart)
      restart_container
      ;;
    help)
      show_help
      ;;
    deploy|*)
      remove_container
      build_image
      start_container
      ;;
  esac

  echo "=== 操作完成 ==="
  echo "容器 $CONTAINER_NAME 状态: $(docker inspect -f '{{.State.Status}}' $CONTAINER_NAME 2>/dev/null || echo '未运行')"
  echo "查看日志: docker logs -f $CONTAINER_NAME"
  echo "重启容器: $0 restart"
}

# 执行主流程
main "$@"
