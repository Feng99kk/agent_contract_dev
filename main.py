# main.py
from fastapi import FastAPI, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from contextlib import asynccontextmanager  # 新增：用于生命周期管理
from app.database import init_database, close_database, get_db

# 确保路由文件名和模块名一致（例如 users.py 对应 from app.routers import users）
from app.routers import user  # 正确导入
from app.routers.workflow_config import WorkflowConfigRouter
from app.routers.llm_provider import LLMProviderRouter
from app.routers.knowledge_file import KnowledgeFileRouter
from app.routers.chat_flow_router import ChatFlowRouter
from app.routers.vanna_training_router import VannaTrainingRouter
from app.routers.workflow_router import WorkflowRouter
from app.routers.agent_workflow_router import AgentWorkflowRouter

import logging.config
import uvicorn


# 配置logger
logger = logging.getLogger()
logger.setLevel(logging.INFO)

# 移除所有现有的handler
for handler in logger.handlers[:]:
    logger.removeHandler(handler)

# 创建新的格式化器和handler
formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(filename)s:%(lineno)d - %(message)s')
console_handler = logging.StreamHandler()
console_handler.setFormatter(formatter)
logger.addHandler(console_handler)

# ------------------------------
# 核心修改：使用 lifespan 替代 on_event
# ------------------------------
@asynccontextmanager
async def lifespan(app: FastAPI):
    # 启动事件（替代 @app.on_event("startup")）
    logger.info("Starting application...")
    await init_database()  # 初始化数据库连接
    yield  # 应用运行阶段
    # 关闭事件（替代 @app.on_event("shutdown")）
    logger.info("Shutting down application...")
    await close_database()  # 关闭数据库连接


# 创建 FastAPI 实例并绑定生命周期
app = FastAPI(lifespan=lifespan)



# 挂载路由（确保每个路由模块中定义了 router 实例）
app.include_router(user.router, prefix="/api/v1/user")
app.include_router(WorkflowConfigRouter()._register_routes(), prefix="/api/v1/workflow_config")
app.include_router(LLMProviderRouter()._register_routes(), prefix="/api/v1/llm_providers")
app.include_router(KnowledgeFileRouter()._register_routes(), prefix="/api/v1/kf")
app.include_router(ChatFlowRouter()._register_routes(), prefix="/api/v1/chat")
app.include_router(VannaTrainingRouter()._register_routes(), prefix="/api/v1/train")
app.include_router(WorkflowRouter()._register_routes(), prefix="/api/v1/workflow")
app.include_router(AgentWorkflowRouter()._register_routes(), prefix="/api/v1/agents")
# 健康检查端点
@app.get("/health", tags=["health"])
async def health_check(db: AsyncSession = Depends(get_db)):
    try:
        result = await db.execute("SELECT 1")
        pg_ok = result.scalar() == 1
        from app.database import db_manager
        mongo_ok = await db_manager.test_mongodb_connection()
        return {
            "status": "ok",
            "postgres": "connected" if pg_ok else "disconnected",
            "mongodb": "connected" if mongo_ok else "disconnected"
        }
    except Exception as e:
        return {"status": "error", "error": str(e)}, 503

@app.get("/")
async def root():
    return {"message": "Hello World"}



if __name__ == "__main__":
    uvicorn.run("main:app", host="0.0.0.0", port=8000,workers=1, timeout_keep_alive=600 ,reload=True)
