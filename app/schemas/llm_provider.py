from pydantic import BaseModel, Field, field_validator
from datetime import datetime
from typing import Optional, Any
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


class LLMProviderBase(BaseModel):
    model_name: str = Field(..., max_length=100, description="模型名称")
    model_type: str = Field(..., max_length=100, description="模型类型 文本\向量")
    provider_type: str = Field(..., max_length=100, description="提供者类型")
    api_key: Optional[str] = Field(None, max_length=255, description="API密钥")
    base_url: str = Field(..., max_length=255, description="模型地址")
    token_number: Optional[int] = Field(40000000, description="令牌数量")
    is_default: Optional[bool] = Field(False, description="是否为默认模型")
    version_no: Optional[int] = Field(None, description="版本号")


class LLMProviderCreate(LLMProviderBase):
    created_by: int = Field(..., max_value=2, description="创建者")


class LLMProviderUpdate(LLMProviderBase):
    id: str = Field(..., description="模型ID")
    updated_by: int = Field(..., max_value=2, description="更新者")


class LLMProviderInDB(LLMProviderBase):
    id: PyObjectId = Field(..., alias="_id", description="模型ID")
    v: int = Field(..., alias="__v", description="版本控制字段")
    created_time: datetime = Field(..., description="创建时间")
    updated_time: Optional[datetime] = Field(None, description="更新时间")
    created_by: int = Field(..., description="创建者")
    updated_by: Optional[int] = Field(None, description="更新者")

    model_config = {
        "validate_by_name": True,
        "json_encoders": {ObjectId: str}
    }


class LLMProviderResponse(BaseModel):
    id: str
    model_name: str
    model_type: str
    provider_type: str
    api_key: Optional[str] = ''
    base_url: str
    token_number: int
    is_default: bool
    created_by: int
    updated_by: Optional[int] = 0
    created_time: Optional[str] = ''
    updated_time: Optional[str] = ''
    version_no: Optional[int] = 0


    # 自定义验证器，强制转换None为默认值
    @field_validator('*', mode='before')
    def replace_none_with_default(cls, v, values, **kwargs):
        field_name = kwargs['field_name']
        if v is None:
            if field_name in ['updated_by', 'version_no']:
                return 0
            elif field_name in ['created_time', 'updated_time']:
                return ''
        return v

    model_config = {
        "from_attributes": True,
        "extra": "ignore"
    }
