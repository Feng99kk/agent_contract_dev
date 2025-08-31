#!/bin/bash
set -e  # 命令出错时退出脚本

# ==================== 基础配置（可根据需求调整默认值）====================
IMAGE_NAME="agents_workflow"
IMAGE_TAG="1.0"
CONTAINER_NAME="agents_workflow"
DEFAULT_HOST_PORT="8000"  # 默认主机端口（原8000，可修改默认值）
CONTAINER_PORT="8000"     # 容器内部端口（通常与应用监听端口一致，无需改）
# 环境变量配置（按需添加）
ENV_VARS=(
  "ENV_NAME=value"
  # "DB_HOST=localhost"  # 示例：数据库地址，需启用时取消注释
  # "DB_PORT=5432"       # 示例：数据库端口，需启用时取消注释
)
# 数据卷挂载配置（按需添加）
VOLUME_MAPPINGS=(
  # "/host/path:/container/path"  # 示例：主机目录:容器目录，需启用时取消注释
)
# ======================================================================

# 显示帮助信息
show_help() {
  echo "用法: $0 [选项] [自定义主机端口]"
  echo "选项:"
  echo "  deploy   - 执行完整部署流程（默认，可省略）"
  echo "  restart  - 仅重启容器"
  echo "  help     - 显示帮助信息"
  echo "示例:"
  echo "  ./deploy.sh          # 使用默认端口（$DEFAULT_HOST_PORT）部署"
  echo "  ./deploy.sh 8080     # 使用自定义端口8080部署"
  echo "  ./deploy.sh restart  # 重启容器"
  exit 1
}

# 检查端口是否空闲（参数：端口号）
check_port_free() {
  local port=$1
  # 使用netstat检查端口是否被占用（支持TCP/UDP）
  if netstat -tuln | grep -q ":$port "; then
    return 1  # 端口已占用
  else
    return 0  # 端口空闲
  fi
}

# 选择主机端口（自动检测默认端口，占用则提示手动输入）
select_host_port() {
  local selected_port=$DEFAULT_HOST_PORT
  # 若用户传入了自定义端口，优先使用
  if [[ $1 =~ ^[0-9]+$ && $1 -ge 1 && $1 -le 65535 ]]; then
    selected_port=$1
  fi

  # 检查端口是否空闲
  if check_port_free $selected_port; then
    echo $selected_port
    return 0
  fi

  # 端口已占用，提示手动输入
  echo "⚠️  端口 $selected_port 已被占用！"
  while true; do
    read -p "请输入空闲的主机端口（1-65535）: " input_port
    # 验证端口格式（数字且在合法范围）
    if [[ $input_port =~ ^[0-9]+$ && $input_port -ge 1 && $input_port -le 65535 ]]; then
      if check_port_free $input_port; then
        echo $input_port
        return 0
      else
        echo "❌ 端口 $input_port 仍被占用，请重新输入！"
      fi
    else
      echo "❌ 无效端口！请输入1-65535之间的数字。"
    fi
  done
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

# 启动容器函数（参数：主机端口）
start_container() {
  local host_port=$1
  echo "=== 启动新容器 $CONTAINER_NAME（主机端口：$host_port）==="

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

  # 启动容器（--restart always 实现开机自启）
  eval "docker run -d \
    -p $host_port:$CONTAINER_PORT \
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
    echo "=== 容器 $CONTAINER_NAME 未在运行，自动选择端口并启动 ==="
    local host_port=$(select_host_port)
    start_container $host_port
  fi
}

# 主流程
main() {
  local host_port=""
  # 解析参数
  case "$1" in
    restart)
      restart_container
      ;;
    help)
      show_help
      ;;
    deploy|*)
      # 处理端口参数（若$1是端口则用$1，否则自动选择；$2是端口则用$2）
      # 移除容器
      remove_container
      if [[ $1 != "deploy" && $1 =~ ^[0-9]+$ ]]; then
        host_port=$(select_host_port $1)
      elif [[ $2 =~ ^[0-9]+$ ]]; then
        host_port=$(select_host_port $2)
      else
        host_port=$(select_host_port)
      fi
      # 执行部署
      build_image
      start_container $host_port
      ;;
  esac

  # 输出结果
  echo -e "\n=== 操作完成 ==="
  if [ "$(docker ps -q -f name=$CONTAINER_NAME)" ]; then
    local used_port=$(docker inspect -f '{{range $p, $conf := .NetworkSettings.Ports}}{{$p}} {{end}}' $CONTAINER_NAME | awk '{split($1,a,":"); print a[1]}')
    echo "✅ 容器 $CONTAINER_NAME 状态：运行中"
    echo "📌 访问地址：http://localhost:$used_port"
    echo "📌 查看日志：docker logs -f $CONTAINER_NAME"
    echo "📌 重启容器：$0 restart"
  else
    echo "❌ 容器 $CONTAINER_NAME 状态：未运行"
    echo "ℹ️  排查命令：docker logs $CONTAINER_NAME"
  fi
}

# 执行主流程
main "$@"
