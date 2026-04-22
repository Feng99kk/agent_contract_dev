# main.py
from fastapi import FastAPI
from app.routers.file_save_router import SaveFileRouter
from app.routers.system_query_router import SystemQueryRouter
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

# 创建 FastAPI 实例并绑定生命周期
app = FastAPI()
# 挂载路由（确保每个路由模块中定义了 router 实例）
app.include_router(SystemQueryRouter()._register_routes(), prefix="/api/v1/rag")
app.include_router(SaveFileRouter()._register_routes(), prefix="/api/v1/file")        #文件上传minio，mysql存储相关信息

# 健康检查端点

@app.get("/")
async def root():
    return {"message": "Hello World"}


if __name__ == "__main__":
    uvicorn.run("main:app", host="0.0.0.0", port=8020,workers=1, timeout_keep_alive=600 ,reload=True)
