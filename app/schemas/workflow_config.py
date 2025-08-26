from pydantic import BaseModel, Field, GetJsonSchemaHandler, ConfigDict, field_validator
from pydantic.json_schema import JsonSchemaValue
from datetime import datetime
from typing import Optional, List, Dict, Any
from bson import ObjectId

from app.models import WorkflowConfig


# 修复的PyObjectId类，兼容Pydantic v2
class PyObjectId(ObjectId):
    @classmethod
    def __get_validators__(cls):
        yield cls.validate

    @classmethod
    def validate(cls, v):
        if not ObjectId.is_valid(v):
            raise ValueError("Invalid ObjectId")
        return ObjectId(v)

    @classmethod
    def __get_pydantic_json_schema__(cls, _source_type: Any, _handler: GetJsonSchemaHandler) -> JsonSchemaValue:
        """替代__modify_schema__，为Pydantic v2提供JSON模式"""
        return {'type': 'string', 'format': 'objectid'}


class WorkflowConfigBase(BaseModel):
    name: str = Field(..., max_length=255, description="工作流名称")
    description: Optional[str] = Field(None, max_length=500, description="工作流描述")
    parent_id: Optional[PyObjectId] = Field(None, description="父工作流ID")
    viewport: Optional[Dict[str, Any]] = Field(None, description="视图配置")
    nodes: Optional[List[Any]] = Field(None, description="节点列表")
    edges: Optional[List[Any]] = Field(None, description="边列表")
    position: Optional[List[Any]] = Field(None, description="位置信息")
    zoom: Optional[float] = Field(None, description="缩放比例")
    version: Optional[str] = Field(None, description="版本字符串")
    versionNo: Optional[int] = Field(None, description="版本号")


class WorkflowConfigCreate(WorkflowConfigBase):
    created_by: str = Field(..., max_length=255, description="创建者")


class WorkflowConfigUpdate(BaseModel):
    id: str = Field(..., max_length=255, description="")
    name: Optional[str] = Field(None, max_length=255, description="工作流名称")
    description: Optional[str] = Field(None, max_length=500, description="工作流描述")
    viewport: Optional[Dict[str, Any]] = Field(None, description="视图配置")
    nodes: Optional[List[Any]] = Field(None, description="节点列表")
    edges: Optional[List[Any]] = Field(None, description="边列表")
    position: Optional[List[Any]] = Field(None, description="位置信息")
    zoom: Optional[float] = Field(None, description="缩放比例")
    updated_by: str = Field(..., max_length=255, description="更新者")
    version: Optional[str] = Field(None, description="版本字符串")
    versionNo: Optional[int] = Field(None, description="版本号")


class WorkflowConfigInDB(WorkflowConfigBase):
    id: PyObjectId = Field(..., alias="id", description="工作流ID")
    v: int = Field(..., description="版本控制字段")
    created_time: datetime = Field(..., description="创建时间")
    updated_time: Optional[datetime] = Field(None, description="更新时间")
    created_by: str = Field(..., description="创建者")
    updated_by: Optional[str] = Field(None, description="更新者")


    model_config = ConfigDict(
        validate_by_name=True,
        json_encoders = {ObjectId: str}
        # 新配置项，替换旧名称
    )

class WorkflowConfigResponse(BaseModel):
    _id: str
    name: str
    description: Optional[str] = ''  # 默认空字符串
    parent_id: Optional[str] = ''    # 默认空字符串
    nodes: List[Dict] = []
    edges: List[Dict] = []
    position: List[float]
    zoom: float
    viewport: Dict
    created_by: Optional[str] = ''
    created_time: Optional[str] = ''
    updated_by: Optional[str] = ''   # 默认空字符串
    updated_time: Optional[str] = '' # 默认空字符串

    # 可选：自定义验证器，强制转换 None 为 ''
    @field_validator('*', mode='before')
    def replace_none_with_empty(cls, v):
        if v is None:
            return ''
        return v

    model_config = {
        "from_attributes": True,
        "extra": "ignore"  # 忽略未定义的字段（如 __v 等）
    }

