import uuid
import json
import asyncio
import redis.asyncio as redis
from fastapi import FastAPI, BackgroundTasks, HTTPException
from fastapi.responses import StreamingResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Dict, List, Optional, AsyncGenerator
from contextlib import asynccontextmanager
from datetime import datetime
from app.config import settings
import logging

# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# 全局变量
redis_pool = None


# 数据模型
class WorkflowRequest(BaseModel):
    input_data: Dict
    workflow_type: str = "default"


class TaskStatus(BaseModel):
    task_id: str
    status: str  # pending, running, completed, failed
    progress: int = 0  # 0-100
    current_step: Optional[str] = None
    result: Optional[Dict] = None
    created_at: str
    updated_at: str


class AgentResult(BaseModel):
    agent_name: str
    status: str
    result: Dict
    execution_time: float
    logs: List[str]


# Lifespan 事件处理器
@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """处理应用启动和关闭事件"""
    global redis_pool

    # 启动时初始化
    logger.info("Initializing application...")

    # 初始化 Redis 连接池
    redis_pool = redis.ConnectionPool.from_url(
        settings.REDIS_URL,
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

    yield  # 应用运行期间

    # 关闭时清理
    logger.info("Shutting down application...")
    if redis_pool:
        await redis_pool.disconnect()
        logger.info("Redis connection pool closed")


# 创建 FastAPI 应用
app = FastAPI(
    title="Agent Workflow API",
    lifespan=lifespan
)

# 添加 CORS 中间件
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# 模拟的 Agent 服务
async def execute_agent(agent_name: str, input_data: Dict) -> AgentResult:
    """模拟执行一个 Agent"""
    logger.info(f"Executing agent: {agent_name}")

    # 模拟不同的处理时间
    processing_time = 2 if "fast" in agent_name else 5

    # 模拟处理逻辑
    await asyncio.sleep(processing_time)

    # 生成一些深度思考过程的日志
    logs = [
        f"{agent_name}: 开始处理数据",
        f"{agent_name}: 分析输入参数",
        f"{agent_name}: 执行核心算法",
        f"{agent_name}: 生成初步结果",
        f"{agent_name}: 验证结果有效性",
        f"{agent_name}: 完成处理"
    ]

    # 模拟结果
    result = {
        "processed": True,
        "input_size": len(str(input_data)),
        "analysis": f"{agent_name} 分析完成",
        "confidence": 0.85,
        "timestamp": datetime.now().isoformat()
    }

    return AgentResult(
        agent_name=agent_name,
        status="completed",
        result=result,
        execution_time=processing_time,
        logs=logs
    )


async def update_task_status(redis_client, task_id: str, **updates):
    """更新Redis中的任务状态"""
    # 获取当前状态
    current_status = await redis_client.get(f"task:{task_id}")
    if current_status:
        status_data = json.loads(current_status)
    else:
        status_data = {
            "task_id": task_id,
            "status": "pending",
            "progress": 0,
            "created_at": datetime.now().isoformat(),
            "updated_at": datetime.now().isoformat()
        }

    # 应用更新
    status_data.update(updates)
    status_data["updated_at"] = datetime.now().isoformat()

    # 保存到Redis
    await redis_client.set(f"task:{task_id}", json.dumps(status_data))

    return status_data


async def execute_workflow(task_id: str, input_data: Dict):
    """执行工作流 - 模拟10个Agent的调用"""
    redis_client = redis.Redis(connection_pool=redis_pool)

    try:
        # 模拟处理间隔
        await asyncio.sleep(30)
        # 更新任务状态为运行中
        await update_task_status(
            redis_client, task_id,
            status="running",
            progress=0,
            current_step="初始化工作流"
        )

        # 定义10个Agent
        agents = [
            "data_preprocessing_agent",
            "semantic_analysis_agent",
            "context_understanding_agent",
            "knowledge_retrieval_agent",
            "reasoning_agent",
            "hypothesis_generation_agent",
            "validation_agent",
            "synthesis_agent",
            "formatting_agent",
            "final_review_agent"
        ]

        results = {}
        all_logs = []

        # 依次执行每个Agent
        for i, agent in enumerate(agents):
            # 更新当前步骤
            await update_task_status(
                redis_client, task_id,
                progress=int((i / len(agents)) * 100),
                current_step=agent
            )

            # 执行Agent
            agent_result = await execute_agent(agent, input_data)
            results[agent] = agent_result.dict()

            # 收集日志
            all_logs.extend(agent_result.logs)

            # 通过Redis发布SSE事件
            sse_data = {
                "type": "agent_completed",
                "task_id": task_id,
                "agent": agent,
                "progress": int(((i + 1) / len(agents)) * 100),
                "result": agent_result.result,
                "logs": agent_result.logs
            }
            await redis_client.publish(f"sse:{task_id}", json.dumps(sse_data))

            # 模拟处理间隔
            await asyncio.sleep(0.5)

        # 生成最终结果
        final_result = {
            "success": True,
            "agents_executed": len(agents),
            "total_processing_time": sum([r["execution_time"] for r in results.values()]),
            "results": results,
            "summary": "所有Agent处理完成，生成最终结果",
            "completed_at": datetime.now().isoformat()
        }

        # 更新任务状态为完成
        await update_task_status(
            redis_client, task_id,
            status="completed",
            progress=100,
            current_step="工作流完成",
            result=final_result
        )

        # 发送最终完成的SSE事件
        sse_data = {
            "type": "workflow_completed",
            "task_id": task_id,
            "result": final_result
        }
        await redis_client.publish(f"sse:{task_id}", json.dumps(sse_data))

    except Exception as e:
        logger.error(f"Workflow execution failed: {e}")

        # 更新任务状态为失败
        await update_task_status(
            redis_client, task_id,
            status="failed",
            current_step=f"错误: {str(e)}"
        )

        # 发送错误SSE事件
        sse_data = {
            "type": "workflow_failed",
            "task_id": task_id,
            "error": str(e)
        }
        await redis_client.publish(f"sse:{task_id}", json.dumps(sse_data))


@app.post("/run_workflow", response_model=TaskStatus)
async def run_workflow(request: WorkflowRequest, background_tasks: BackgroundTasks):
    """启动工作流执行"""
    # 生成任务ID
    task_id = str(uuid.uuid4())

    # 初始化Redis连接
    redis_client = redis.Redis(connection_pool=redis_pool)

    # 创建初始任务状态
    initial_status = {
        "task_id": task_id,
        "status": "pending",
        "progress": 0,
        "created_at": datetime.now().isoformat(),
        "updated_at": datetime.now().isoformat(),
        "input_data": request.dict(),
        "result": None
    }

    # 保存到Redis
    await redis_client.set(f"task:{task_id}", json.dumps(initial_status))

    # 在后台启动工作流执行
    background_tasks.add_task(execute_workflow, task_id, request.input_data)

    return initial_status


@app.get("/task_status/{task_id}", response_model=TaskStatus)
async def get_task_status(task_id: str):
    """获取任务状态"""
    redis_client = redis.Redis(connection_pool=redis_pool)

    # 从Redis获取任务状态
    status_data = await redis_client.get(f"task:{task_id}")
    if not status_data:
        raise HTTPException(status_code=404, detail="Task not found")

    return json.loads(status_data)


@app.get("/sse/{task_id}")
async def sse_updates(task_id: str):
    """SSE端点，用于实时推送任务更新"""
    redis_client = redis.Redis(connection_pool=redis_pool)

    # 验证任务是否存在
    task_exists = await redis_client.exists(f"task:{task_id}")
    if not task_exists:
        raise HTTPException(status_code=404, detail="Task not found")

    # 创建SSE响应
    async def event_generator():
        # 创建Redis发布订阅连接
        pubsub = redis_client.pubsub()
        await pubsub.subscribe(f"sse:{task_id}")

        try:
            # 发送初始状态
            initial_status = await redis_client.get(f"task:{task_id}")
            if initial_status:
                yield f"data: {json.dumps({'type': 'initial_status', 'data': json.loads(initial_status)})}\n\n"

            # 监听Redis频道的新消息
            while True:
                message = await pubsub.get_message(ignore_subscribe_messages=True, timeout=30.0)
                if message is not None:
                    data = message['data']
                    yield f"data: {data}\n\n"

                # 添加心跳保持连接活跃
                yield ": heartbeat\n\n"
                await asyncio.sleep(1)

        except asyncio.CancelledError:
            # 客户端断开连接
            await pubsub.unsubscribe(f"sse:{task_id}")
            logger.info(f"SSE connection closed for task {task_id}")
        finally:
            await pubsub.close()

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no"  # 禁用Nginx缓冲
        }
    )


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000)