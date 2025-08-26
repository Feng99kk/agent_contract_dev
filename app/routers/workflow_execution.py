# app/routers/workflow_execution.py
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from app.database import get_db
from app.services import workflow_execution_log
from app.schemas import ExecutionLogSchema

router = APIRouter(
    prefix="/workflow-executions",
    tags=["workflow_executions"],
)

@router.post("/log", status_code=status.HTTP_201_CREATED)
async def log_workflow_execution(
    log_data: ExecutionLogSchema,
    db: AsyncSession = Depends(get_db)
):
    """记录工作流执行日志"""
    try:
        log_id = await workflow_execution_log.log_execution_step(log_data)
        if log_id:
            return {"log_id": log_id}
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to log execution step"
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )

@router.get("/{workflow_id}/logs", response_model=list[ExecutionLogSchema])
async def get_workflow_execution_logs(
    workflow_id: str,
    limit: int = 100,
    db: AsyncSession = Depends(get_db)
):
    """获取工作流执行日志"""
    logs = await workflow_execution_log.get_execution_logs(workflow_id, limit)
    return logs

@router.get("/{workflow_id}/stats")
async def get_workflow_execution_stats(
    workflow_id: str,
    db: AsyncSession = Depends(get_db)
):
    """获取工作流执行统计"""
    stats = await workflow_execution_log.aggregate_execution_stats(workflow_id)
    return stats