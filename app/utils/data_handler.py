import json
import logging
from datetime import datetime
from bson import ObjectId
import redis.asyncio as redis
from typing import List, Dict
from contextlib import asynccontextmanager
from app.config import Settings

logger = logging.getLogger(__name__)

# Redis 连接池（全局变量）
redis_pool = None


# Lifespan 事件处理器
@asynccontextmanager
async def lifespan(app):
    """处理应用启动和关闭事件"""
    global redis_pool

    # 启动时初始化
    logger.info("Initializing Redis connection...")

    # 初始化 Redis 连接池
    redis_pool = redis.ConnectionPool.from_url(
        Settings.REDIS_URL,
        decode_responses=True,
        max_connections=10
    )

    # 测试 Redis 连接
    try:
        redis_client = redis.Redis(connection_pool=redis_pool)
        await redis_client.ping()
        logger.info("Redis connection established successfully")
    except Exception as e:
        logger.error(f"Failed to connect to Redis: {e}")
        raise

    # yield  # 应用运行期间

    # 关闭时清理
    logger.info("Closing Redis connection...")
    if redis_pool:
        await redis_pool.disconnect()
        logger.info("Redis connection closed")

def get_redis_pool():
    """处理应用启动和关闭事件"""
    # 启动时初始化
    logger.info("Initializing Redis connection...")

    # 初始化 Redis 连接池
    redis_pool = redis.ConnectionPool.from_url(
        Settings.REDIS_URL,
        decode_responses=True,
        max_connections=Settings.REDIS_MAX_CONNECTIONS
    )
    return redis_pool

async def get_redis_client() -> redis.Redis:
    global redis_pool
    if redis_pool is None:
        logger.warning("Redis 连接池尚未初始化")
        try:
            redis_pool = redis.ConnectionPool.from_url(
                Settings.REDIS_URL,
                decode_responses=True,
                max_connections=Settings.MAX_CONNECTIONS
            )
            redis_client = redis.Redis(connection_pool=redis_pool)
            await redis_client.ping()
            logger.info("Redis connection established successfully")
            return redis_client
        except Exception as e:
            logger.error(f"Failed to connect to Redis: {e}")
            raise  # 抛出异常，阻止应用启动
    else:
        return redis.Redis(connection_pool=redis_pool)


def transfer_data(result):
    extracted_content = ""
    parsed_result = ""
    if result:
        # 尝试解析result中的特定格式内容（包含在<think>和</think>之间）
        logger.info(f"execute_workflow...isinstance:{isinstance(result, str)}")
        if isinstance(result, str):
            # 使用正则表达式提取标记内容
            extracted_content, parsed_result = extract_after_delimiter(result)
        elif isinstance(result, dict) and 'result' in result and isinstance(result['result'], str):
            extracted_content, parsed_result = extract_after_delimiter(result['result'])
            result['result'] = parsed_result
    return extracted_content, parsed_result


def extract_after_delimiter(text, delimiter='</think>'):
    """
        提取文本中指定分隔符后面的所有内容

        参数:
            text: 待处理的原始文本
            delimiter: 分隔符字符串，默认为'</think>'

        返回:
            分隔符后面的内容字符串，如果未找到分隔符则返回空字符串

        异常:
            如果输入的text或delimiter不是字符串，会抛出TypeError
        """
    # 验证输入类型
    logger.info(f"得到text:{text}")
    if not isinstance(text, str) or not isinstance(delimiter, str):
        raise TypeError("text和delimiter必须是字符串类型")

    # 处理空分隔符的情况
    if not delimiter:
        raise ValueError("分隔符不能是空字符串")

    # 查找分隔符在文本中的位置
    delimiter_index = text.find(delimiter)

    # 如果找到分隔符，返回分隔符后面的内容
    if delimiter_index != -1:
        # 计算分隔符结束的位置
        content_start = delimiter_index + len(delimiter)
        # 返回从分隔符结束位置到文本末尾的内容
        return text[:content_start + 1], text[content_start:]
    else:
        # 未找到分隔符，返回空字符串
        return "", text


async def update_task_status(task_id, content):
    extracted_contents = []
    extracted_contents.append({
        "content": content
    })
    return await update_task_extracted_content(task_id, extracted_contents)


async def update_task_extracted_content(task_id: str, extracted_contents: List[Dict],
                                        is_final: bool = False):
    """更新Redis中任务状态的提取内容，修复编码和序列化问题"""
    redis_client = await get_redis_client()
    # 获取当前任务状态
    current_status = await redis_client.get(f"task:{task_id}")
    if current_status:
        # 确保从Redis获取的数据正确解码
        if isinstance(current_status, bytes):
            status_data = json.loads(current_status.decode('utf-8'))
        else:
            status_data = json.loads(current_status)
    else:
        raise ValueError(f"任务ID {task_id} 不存在")

    # 处理extracted_contents中的编码问题，确保content是字符串类型
    processed_contents = []
    for item in extracted_contents:
        processed_item = item.copy()
        # 处理可能的字节类型content，转换为字符串
        if isinstance(processed_item.get('content'), bytes):
            processed_item['content'] = processed_item['content'].decode('utf-8')
        # 移除多余的转义字符（如\\n转义为\n）
        if isinstance(processed_item.get('content'), str):
            processed_item['content'] = processed_item['content'].replace('\\\\n', '\n')
        processed_contents.append(processed_item)

    logger.info(f"处理后的extracted_contents: {processed_contents}")
    # 更新提取内容字段
    status_data['extracted_contents'] = processed_contents

    # 如果是最终更新，将提取内容汇总到result中
    if is_final:
        # 优化存储结构，避免嵌套过深
        status_data['result'] = {
            **status_data.get('result', {}),
            'extracted_contents': processed_contents,
            'finalized_at': datetime.now().isoformat()  # 添加时间戳便于追踪
        }

    # 序列化配置：确保非ASCII字符正常显示，避免多余转义
    json_options = {
        'default': _json_serializer,
        'ensure_ascii': False,  # 关键：允许非ASCII字符直接显示
        'indent': 2,
        'separators': (',', ': ')
    }

    # 保存更新后的状态到Redis - 不再编码为bytes
    await redis_client.set(
        f"task:{task_id}",
        json.dumps(status_data, **json_options)  # 直接使用字符串
    )

    # 发送SSE更新通知 - 不再编码为bytes
    sse_payload = {
        "type": "extracted_content_updated",
        "task_id": task_id,
        "extracted_contents": processed_contents,
        "is_final": is_final,
        "timestamp": datetime.now().timestamp()
    }

    # 直接发布JSON字符串
    await redis_client.publish(
        f"sse:{task_id}",
        json.dumps(sse_payload, **json_options)
    )


# 其他辅助方法（如_json_serializer）...
def _json_serializer(obj):
    """JSON序列化器，处理特殊类型"""
    if isinstance(obj, (datetime, ObjectId)):
        return str(obj)
    elif hasattr(obj, '__dict__'):
        return obj.__dict__
    else:
        return str(obj)
