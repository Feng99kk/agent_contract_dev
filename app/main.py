from fastapi import FastAPI, HTTPException, BackgroundTasks
from contextlib import asynccontextmanager
from typing import Dict, Any, List
from datetime import datetime
import asyncio

from app.taskiq_broker import broker, result_backend
from app.tasks import execute_workflow_task, process_data_task

# 任务存储（实际应用中应使用数据库）
task_store: Dict[str, Dict[str, Any]] = {}


@asynccontextmanager
async def lifespan(app: FastAPI):
    # 启动应用
    if not broker.is_worker_process:
        await broker.startup()
    yield
    # 关闭应用
    if not broker.is_worker_process:
        await broker.shutdown()


app = FastAPI(lifespan=lifespan)


@app.post("/tasks/workflow")
async def create_workflow_task(parameters: dict):
    """创建工作流任务"""
    try:
        # 发送任务到 RedisStreamBroker
        task = await execute_workflow_task.kiq(parameters)

        # 存储任务信息
        task_id = task.task_id
        task_store[task_id] = {
            "task_id": task_id,
            "type": "workflow",
            "status": "pending",
            "parameters": parameters,
            "created_at": datetime.now(),
            "updated_at": datetime.now()
        }

        return {"task_id": task_id, "message": "工作流任务已创建"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/tasks/process-data")
async def create_process_data_task(data: dict, multiplier: int = 2):
    """创建数据处理任务"""
    try:
        # 发送任务到 RedisStreamBroker
        task = await process_data_task.kiq(data, multiplier)

        # 存储任务信息
        task_id = task.task_id
        task_store[task_id] = {
            "task_id": task_id,
            "type": "process_data",
            "status": "pending",
            "parameters": {"data": data, "multiplier": multiplier},
            "created_at": datetime.now(),
            "updated_at": datetime.now()
        }

        return {"task_id": task_id, "message": "数据处理任务已创建"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/tasks/{task_id}")
async def get_task_status(task_id: str):
    """获取任务状态"""
    try:
        # 检查任务是否存在
        if task_id not in task_store:
            raise HTTPException(status_code=404, detail="任务不存在")

        # 获取任务信息
        task_info = task_store[task_id]

        # 尝试获取任务结果
        try:
            result = await result_backend.get_result(task_id)
            if result and result.is_ready:
                # 更新任务状态
                if result.is_success:
                    task_info["status"] = "completed"
                    task_info["result"] = result.return_value
                else:
                    task_info["status"] = "failed"
                    task_info["error"] = str(result.exc)

                task_info["updated_at"] = datetime.now()
        except Exception as e:
            # 结果尚未准备好或获取失败
            print(f"获取任务结果失败: {e}")
            pass

        return task_info
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/tasks")
async def list_tasks(limit: int = 10, offset: int = 0):
    """获取任务列表"""
    tasks = list(task_store.values())
    # 按创建时间倒序排序
    tasks.sort(key=lambda x: x["created_at"], reverse=True)
    return tasks[offset:offset + limit]


@app.post("/tasks/{task_id}/retry")
async def retry_task(task_id: str):
    """重试任务"""
    try:
        # 检查任务是否存在
        if task_id not in task_store:
            raise HTTPException(status_code=404, detail="任务不存在")

        task_info = task_store[task_id]

        # 只有失败的任务才能重试
        if task_info["status"] != "failed":
            raise HTTPException(status_code=400, detail="只能重试失败的任务")

        # 根据任务类型重试
        if task_info["type"] == "workflow":
            task = await execute_workflow_task.kiq(task_info["parameters"])
        elif task_info["type"] == "process_data":
            params = task_info["parameters"]
            task = await process_data_task.kiq(params["data"], params.get("multiplier", 2))
        else:
            raise HTTPException(status_code=400, detail="未知的任务类型")

        # 更新任务信息
        new_task_id = task.task_id
        task_store[new_task_id] = {
            "task_id": new_task_id,
            "type": task_info["type"],
            "status": "pending",
            "parameters": task_info["parameters"],
            "created_at": datetime.now(),
            "updated_at": datetime.now(),
            "retried_from": task_id
        }

        return {"task_id": new_task_id, "message": "任务已重试"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/health")
async def health_check():
    """健康检查端点"""
    try:
        # 检查 Redis 连接
        await broker.ping()
        return {
            "status": "healthy",
            "broker": "redis_stream",
            "timestamp": datetime.now().isoformat()
        }
    except Exception as e:
        raise HTTPException(status_code=503, detail=f"服务不可用: {str(e)}")