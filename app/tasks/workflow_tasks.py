from taskiq_redis import RedisStreamBroker
from taskiq_redis import RedisAsyncResultBackend
from redis.asyncio import ConnectionPool
import asyncio

# 创建 Redis 连接池
redis_pool = ConnectionPool.from_url(
    "redis://localhost:6379/0",
    max_connections=20,
    decode_responses=False  # Redis Streams 需要 bytes
)

# 创建 RedisStreamBroker
broker = RedisStreamBroker(
    "redis://localhost:6379/0",
    stream_max_length=10000,  # Stream 最大长度
    # 使用连接池而不是单个连接
    redis_pool=redis_pool
)

# 配置结果后端
result_backend = RedisAsyncResultBackend(
    redis_url="redis://localhost:6379/1",  # 可以使用不同的数据库
    result_ex_time=3600  # 结果过期时间（秒）
)
broker.result_backend = result_backend

# 配置任务选项
broker.task_default_retry_count = 3  # 默认重试次数
broker.task_default_retry_delay = 5  # 默认重试延迟（秒）


# 可选：配置中间件
@broker.middlewares
class LoggingMiddleware:
    async def pre_send(self, message):
        print(f"准备发送消息: {message.task_name}")
        return message

    async def post_send(self, message):
        print(f"消息已发送: {message.task_name}")
        return message

    async def pre_execute(self, message):
        print(f"开始执行任务: {message.task_name}")
        return message

    async def post_execute(self, message, result, exception):
        if exception:
            print(f"任务执行失败: {message.task_name}, 错误: {exception}")
        else:
            print(f"任务执行成功: {message.task_name}, 结果: {result}")
        return result, exception