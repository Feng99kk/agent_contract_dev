from pydantic import BaseModel, Field
from typing import Optional, Dict, Any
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


class TrainingFileBase(BaseModel):
    """训练文件基础Schema，包含共用字段"""
    parent_id: Optional[str] = Field(None, description="父目录ID")
    is_directory: bool = Field(..., description="是否为目录")
    file_type: Optional[str] = Field(None, max_length=20, description="文件类型")
    collection_name: Optional[str] = Field(None, max_length=100, description="所属集合")
    minio_path: Optional[str] = Field(None, max_length=1000, description="MinIO存储路径")
    file_size: Optional[int] = Field(None, description="文件大小(字节)")
    file_extension: Optional[str] = Field(None, max_length=100, description="文件扩展名")
    file_name: str = Field(..., max_length=255, description="文件名")
    description: Optional[str] = Field(None, max_length=255, description="描述")
    status: Optional[str] = Field(None, max_length=20, description="状态")
    version_no: Optional[int] = Field(0, description="版本号")


class TrainingFileCreate(TrainingFileBase):
    """创建训练文件时使用的Schema"""
    created_by: int = Field(..., description="创建者ID")


class TrainingFileUpdate(BaseModel):
    """更新训练文件时使用的Schema"""
    id: str = Field(..., description="训练文件ID")
    parent_id: Optional[str] = Field(None, description="父目录ID")
    is_directory: Optional[bool] = Field(None, description="是否为目录")
    file_type: Optional[str] = Field(None, max_length=20, description="文件类型")
    collection_name: Optional[str] = Field(None, max_length=100, description="所属集合")
    minio_path: Optional[str] = Field(None, max_length=1000, description="MinIO存储路径")
    file_size: Optional[int] = Field(None, description="文件大小(字节)")
    file_extension: Optional[str] = Field(None, max_length=100, description="文件扩展名")
    file_name: Optional[str] = Field(None, max_length=255, description="文件名")
    description: Optional[str] = Field(None, max_length=255, description="描述")
    status: Optional[str] = Field(None, max_length=20, description="状态")
    updated_by: int = Field(..., description="更新者ID")
    version_no: Optional[int] = Field(None, description="版本号")


class TrainingFileInDB(TrainingFileBase):
    """数据库中训练文件的Schema"""
    id: PyObjectId = Field(..., alias="_id", description="训练文件ID")
    created_time: datetime = Field(..., description="创建时间")
    updated_time: Optional[datetime] = Field(None, description="更新时间")
    created_by: int = Field(..., description="创建者ID")
    updated_by: Optional[int] = Field(None, description="更新者ID")

    model_config = {
        "validate_by_name": True,
        "json_encoders": {ObjectId: str}
    }


class TrainingFileResponse(TrainingFileBase):
    """API返回的训练文件Schema"""
    id: str = Field(..., description="训练文件ID")
    created_time: Optional[str] = Field("", description="创建时间")
    updated_time: Optional[str] = Field("", description="更新时间")
    created_by: Optional[int] = Field(0, description="创建者ID")
    updated_by: Optional[int] = Field(0, description="更新者ID")

    model_config = {
        "from_attributes": True,
        "extra": "ignore"
    }
