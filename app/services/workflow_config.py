# app/services/workflow_config.py
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from .. import models
from ..schemas.workflow_config import WorkflowConfigCreate,WorkflowConfigUpdate,WorkflowConfig

from ..exceptions import NotFoundException, ConflictException


async def get_workflow_config(db: AsyncSession, config_id: int):
    result = await db.execute(
        select(models.WorkflowConfig).filter(models.WorkflowConfig.id == config_id)
    )
    config = result.scalars().first()
    if not config:
        raise NotFoundException("Workflow config not found")
    return config


async def get_workflow_config_by_name(db: AsyncSession, name: str):
    result = await db.execute(
        select(models.WorkflowConfig).filter(models.WorkflowConfig.name == name)
    )
    return result.scalars().first()


async def get_workflow_configs(db: AsyncSession, owner_id: int, skip: int = 0, limit: int = 100):
    result = await db.execute(
        select(models.WorkflowConfig)
        .filter(models.WorkflowConfig.owner_id == owner_id)
        .offset(skip)
        .limit(limit)
    )
    return result.scalars().all()


async def create_workflow_config(db: AsyncSession, config: WorkflowConfigCreate):
    # 检查名称是否已存在
    existing_config = await get_workflow_config_by_name(db, config.name)
    if existing_config:
        raise ConflictException("Workflow config with this name already exists")

    db_config = models.WorkflowConfig(
        name=config.name,
        description=config.description,
        config_data=config.config_data,
        owner_id=config.owner_id
    )
    db.add(db_config)
    await db.commit()
    await db.refresh(db_config)
    return db_config


async def update_workflow_config(db: AsyncSession, config_id: int, config: WorkflowConfigUpdate):
    db_config = await get_workflow_config(db, config_id)

    # 如果名称被修改，检查新名称是否已存在
    if db_config.name != config.name:
        existing_config = await get_workflow_config_by_name(db, config.name)
        if existing_config and existing_config.id != config_id:
            raise ConflictException("Workflow config with this name already exists")

    db_config.name = config.name
    db_config.description = config.description
    db_config.config_data = config.config_data

    await db.commit()
    await db.refresh(db_config)
    return db_config


async def delete_workflow_config(db: AsyncSession, config_id: int):
    db_config = await get_workflow_config(db, config_id)
    await db.delete(db_config)
    await db.commit()
    return {"message": "Workflow config deleted successfully"}