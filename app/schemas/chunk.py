from pydantic import BaseModel, Field, field_validator
from datetime import datetime
from typing import Optional, Dict, Any
from bson import ObjectId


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
    def __get_pydantic_json_schema__(cls, _source_type: Any, _handler) -> dict:
        """替代__modify_schema__，为Pydantic v2提供JSON模式"""
        return {'type': 'string', 'format': 'objectid'}


class ChunkBase(BaseModel):
    file_id: str = Field(..., description="关联的文件ID")
    chunk_content: str = Field(..., max_length=2000, description="分块内容")
    chunk_index: int = Field(..., description="分块序号")
    chunk_type: str = Field("text", max_length=20, description="分块类型")
    status: str = Field("created", max_length=20, description="分块状态")
    version_no: Optional[int] = Field(0, description="版本号")


class ChunkCreate(ChunkBase):
    created_by: int = Field(..., description="创建者ID")


class ChunkUpdate(BaseModel):
    id: str = Field(..., description="分块ID")
    chunk_content: Optional[str] = Field(None, max_length=2000, description="分块内容")
    status: Optional[str] = Field(None, max_length=20, description="分块状态")
    vector_id: Optional[str] = Field(None, max_length=100, description="向量ID")
    updated_by: int = Field(..., description="更新者ID")


class ChunkInDB(ChunkBase):
    id: PyObjectId = Field(..., alias="_id", description="分块ID")
    chunk_id: Optional[str] = Field(None, max_length=100, description="分块标识")
    chunk_size: Optional[int] = Field(None, description="分块大小")
    chunk_hash: Optional[str] = Field(None, max_length=100, description="内容哈希")
    metadata: Optional[Dict[str, Any]] = Field(None, description="元数据")
    vector_id: Optional[str] = Field(None, max_length=100, description="向量ID")
    created_time: datetime = Field(..., description="创建时间")
    updated_time: Optional[datetime] = Field(None, description="更新时间")
    created_by: int = Field(..., description="创建者ID")
    updated_by: Optional[int] = Field(None, description="更新者ID")

    model_config = {
        "validate_by_name": True,
        "json_encoders": {ObjectId: str}
    }


class ChunkResponse(BaseModel):
    id: str
    file_id: str
    chunk_id: Optional[str] = ""
    chunk_content: str
    chunk_index: int
    chunk_size: Optional[int] = 0
    chunk_hash: Optional[str] = ""
    chunk_type: str
    status: str
    created_by: int
    updated_by: Optional[int] = 0
    created_time: Optional[str] = ""
    updated_time: Optional[str] = ""
    metadata: Optional[Dict[str, Any]] = {}
    vector_id: Optional[str] = ""
    version_no: Optional[int] = 0

    # 自定义验证器，强制转换None为默认值
    @field_validator('*', mode='before')
    def replace_none_with_default(cls, v, values, **kwargs):
        field_name = kwargs['field_name']
        if v is None:
            if field_name in ['updated_by', 'version_no', 'chunk_size']:
                return 0
            elif field_name in ['created_time', 'updated_time', 'chunk_id', 'chunk_hash', 'vector_id']:
                return ''
            elif field_name == 'metadata':
                return {}
        return v

    model_config = {
        "from_attributes": True,
        "extra": "ignore"
    }
