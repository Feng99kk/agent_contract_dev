import asyncio
from fastapi import HTTPException, APIRouter
from typing import List
import logging
from .base_router import BaseRouter
from ..services.workflow_config_service import WorkflowConfigService
from ..schemas.task import TaskResponse, TaskCreate, TaskStatus
from pydantic import BaseModel

from app.tasks import execute_workflow_task

logger = logging.getLogger(__name__)
workflow_service = WorkflowConfigService()

class WorkflowRequest(BaseModel):
    parameters: dict
class TasksRouter(BaseRouter):
    def __init__(self):
        logger.info("Initializing TasksRouter")
        super().__init__()
        self.router = APIRouter()  # 直接初始化APIRouter
        self._register_routes()  # 注册路由，不返回值

    def _register_routes(self):
        """注册所有路由处理方法"""
        # 关键修复：传递函数引用（不带括号），而不是调用函数
        self.router.post("/execute", response_model=TaskResponse)(self.execute_workflow)
        self.router.get("/result/{task_id}", response_model=TaskResponse)(self.execute_workflow)
        # 其他路由可以这样注册
        # self.router.post("/createTask", response_model=TaskResponse)(self.create_task)
        # self.router.get("/getTask/{task_id}", response_model=TaskResponse)(self.get_task_status)
        return self.router

    def execute_workflow(request: WorkflowRequest):
        """提交工作流任务"""
        task_id = submit_workflow_task(request.parameters)
        return {"task_id": task_id, "status": "submitted"}

    def get_workflow_result(task_id: str):
        """查询工作流任务结果"""
        try:
            return get_task_result(task_id)
        except KeyError:
            raise HTTPException(status_code=404, detail="任务ID不存在")
    # 其他方法保持不变...
