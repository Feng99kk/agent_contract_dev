from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import datetime
from bson import ObjectId


# 自定义ObjectId类型，用于Pydantic验证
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
    def __get_pydantic_json_schema__(cls, _source_type: Any, _handler) -> dict:
        return {'type': 'string', 'format': 'objectid'}


class ChatFlowConfigBase(BaseModel):
    """聊天流程配置基础Schema，包含共用字段"""
    name: str = Field(..., max_length=255, description="流程名称")
    description: Optional[str] = Field(None, max_length=500, description="流程描述")
    nodes: Optional[List[Any]] = Field([], description="节点列表")
    edges: Optional[List[Any]] = Field([], description="边列表")
    position: Optional[List[Any]] = Field([], description="位置信息")
    zoom: Optional[float] = Field(None, description="缩放比例")
    viewport: Optional[Dict[str, Any]] = Field(None, description="视图配置")
    version: Optional[str] = Field(None, description="版本标识")
    version_no: Optional[int] = Field(0, description="版本号")


class ChatFlowConfigCreate(ChatFlowConfigBase):
    """创建聊天流程配置时使用的Schema"""
    created_by: str = Field(..., max_length=255, description="创建者")


class ChatFlowConfigUpdate(BaseModel):
    """更新聊天流程配置时使用的Schema"""
    id: str = Field(..., description="流程配置ID")
    name: Optional[str] = Field(None, max_length=255, description="流程名称")
    description: Optional[str] = Field(None, max_length=500, description="流程描述")
    nodes: Optional[List[Any]] = Field(None, description="节点列表")
    edges: Optional[List[Any]] = Field(None, description="边列表")
    position: Optional[List[Any]] = Field(None, description="位置信息")
    zoom: Optional[float] = Field(None, description="缩放比例")
    viewport: Optional[Dict[str, Any]] = Field(None, description="视图配置")
    version: Optional[str] = Field(None, description="版本标识")
    version_no: Optional[int] = Field(None, description="版本号")
    updated_by: str = Field(..., max_length=255, description="更新者")


class ChatFlowConfigInDB(ChatFlowConfigBase):
    """数据库中聊天流程配置的Schema"""
    id: PyObjectId = Field(..., alias="_id", description="流程配置ID")
    created_time: datetime = Field(..., description="创建时间")
    updated_time: Optional[datetime] = Field(None, description="更新时间")
    created_by: str = Field(..., description="创建者")
    updated_by: Optional[str] = Field(None, description="更新者")

    model_config = {
        "validate_by_name": True,
        "json_encoders": {ObjectId: str}
    }


class ChatFlowConfigResponse(ChatFlowConfigBase):
    """API返回的聊天流程配置Schema"""
    id: str = Field(..., description="流程配置ID")
    created_time: Optional[str] = Field("", description="创建时间")
    updated_time: Optional[str] = Field("", description="更新时间")
    created_by: Optional[str] = Field("", description="创建者")
    updated_by: Optional[str] = Field("", description="更新者")

    model_config = {
        "from_attributes": True,
        "extra": "ignore"
    }
