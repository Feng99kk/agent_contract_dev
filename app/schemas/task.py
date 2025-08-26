from pydantic import BaseModel
from typing import Optional, Any, Dict
from enum import Enum
from datetime import datetime

class TaskStatus(str, Enum):
    PENDING = "PENDING"
    STARTED = "STARTED"
    SUCCESS = "SUCCESS"
    FAILURE = "FAILURE"
    REVOKED = "REVOKED"

class TaskBase(BaseModel):
    workflow_name: str
    prompt: str
    parameters: Optional[Dict[str, Any]]

class TaskCreate(TaskBase):
    pass

class TaskResponse(BaseModel):
    task_id: str
    status: TaskStatus
    result: Optional[Any] = None
    error: Optional[str] = None
    date_created: Optional[datetime] = None
    date_done: Optional[datetime] = None

    model_config = {
        "from_attributes": True,
        "extra": "ignore"
    }
