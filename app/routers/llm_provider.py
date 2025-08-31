from fastapi import Depends, status
from typing import Dict, Any
from bson.objectid import ObjectId

from .base_router import BaseRouter
from ..dependencies import get_db
from ..services.llm_provider_service import LLMProviderService
from ..schemas.llm_provider import LLMProviderCreate, LLMProviderUpdate
from ..schemas.common import ApiResponse
from ..utils.db_utils import paginate_query
from ..exceptions import (
    NotFoundException,
    DatabaseException,
    ValidationException
)
import logging

logger = logging.getLogger(__name__)
provider_service = LLMProviderService()


class LLMProviderRouter(BaseRouter):
    def __init__(self):
        logger.info("Initializing LLMProviderRouter")
        super().__init__()
        self.router = self._register_routes()

    def _register_routes(self):
        """注册所有路由处理方法"""
        # 分页查询LLM提供商列表
        self.router.post(
            "/queryLLMProviderList",
            response_model=ApiResponse,
            summary="分页查询LLM提供商列表",
            description="分页查询系统中已配置的LLM提供商列表，支持按名称、类型、状态等条件筛选",
            tags=["LLM提供商管理"]
        )(self.query_llm_provider_list)

        # 按参数查询LLM提供商
        self.router.post(
            "/findLLMProviderByParam",
            response_model=ApiResponse,
            summary="按参数查询LLM提供商",
            description="根据指定参数（如提供商ID、名称、类型）查询匹配的LLM提供商信息",
            tags=["LLM提供商管理"]
        )(self.find_llm_provider_by_param)

        # 保存LLM提供商配置
        self.router.post(
            "/saveLLMProvider",
            response_model=ApiResponse,
            status_code=status.HTTP_201_CREATED,
            summary="保存LLM提供商配置",
            description="创建新的LLM提供商配置（如OpenAI、Anthropic等），包含API密钥、访问地址等信息",
            tags=["LLM提供商管理"]
        )(self.save_llm_provider)

        # 更新LLM提供商配置
        self.router.post(
            "/updateLLMProvider",
            response_model=ApiResponse,
            summary="更新LLM提供商配置",
            description="修改已有LLM提供商的配置信息（如API密钥、超时设置、启用状态等）",
            tags=["LLM提供商管理"]
        )(self.update_llm_provider)

        # 删除LLM提供商配置
        self.router.post(
            "/deleteLLMProvider",
            response_model=ApiResponse,
            summary="删除LLM提供商配置",
            description="根据提供商ID删除对应的LLM提供商配置，删除后将无法使用该提供商的服务",
            tags=["LLM提供商管理"]
        )(self.delete_llm_provider)

        # 获取LLM提供商详情
        self.router.post(
            "/getLLMProvider",
            response_model=ApiResponse,
            summary="获取LLM提供商详情",
            description="根据提供商ID查询LLM提供商的详细配置信息，包括连接参数和使用状态",
            tags=["LLM提供商管理"]
        )(self.get_llm_provider)

        return self.router

    def build_param(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """构建查询参数的辅助函数"""
        params = {}
        if data.get('model_name'):
            params['model_name'] = data.get('model_name')
        if data.get('id'):
            params['id'] = ObjectId(data.get('id'))
        if data.get('model_type'):
            params['model_type'] = data.get('model_type')
        if data.get('provider_type'):
            params['provider_type'] = data.get('provider_type')
        if data.get('is_default') is not None:
            params['is_default'] = data.get('is_default')
        return params

    async def query_llm_provider_list(
            self,
            data: Dict[str, Any],
            db=Depends(get_db)
    ):
        """分页查询LLM提供者列表"""
        try:
            logger.info("call query_llm_provider_list")

            # 处理分页参数
            ui_page = data.get('page', {})
            params = self.build_param(data)

            # 获取分页数据
            queryset, ui_page = paginate_query('llm_providers', ui_page, params)

            # 转换为字典列表并返回结果
            dict_list = [self._to_dict(item) for item in queryset]
            return ApiResponse(
                status=200,
                message="success",
                data=dict_list,
                page=ui_page
            )
        except Exception as e:
            logger.error(f"Error querying LLM provider list: {str(e)}", exc_info=True)
            raise DatabaseException("Failed to query LLM provider list") from e

    async def find_llm_provider_by_param(
            self,
            data: Dict[str, Any]
    ):
        """根据参数查询LLM提供者"""
        try:
            queryset = provider_service.find_llm_provider_by_param(data)
            dict_list = [obj.to_dict() for obj in queryset]
            return ApiResponse(
                status=200,
                message="success",
                data=dict_list  # data字段填充工作流详情
            )
        except Exception as e:
            logger.error(f"Error finding LLM provider by param: {str(e)}", exc_info=True)
            raise DatabaseException("Failed to find LLM provider by parameters") from e

    async def save_llm_provider(
            self,
            provider: LLMProviderCreate
    ):
        """保存新的LLM提供者配置"""
        try:
            if logger.isEnabledFor(logging.DEBUG):
                logger.info("call save_llm_provider")

            # 准备保存数据
            provider_data = provider.dict()
            llm_provider = provider_service.save_llm_provider(provider_data)

            result = llm_provider.to_dict()
            logger.info(f"LLM provider saved successfully, result: {result}")

            return ApiResponse(
                status=200,
                message="success",
                data=result
            )
        except Exception as e:
            logger.error(f"Error saving LLM provider: {str(e)}", exc_info=True)
            raise DatabaseException("Failed to save LLM provider") from e

    async def update_llm_provider(
            self,
            provider: LLMProviderUpdate
    ):
        """更新LLM提供者配置"""
        try:
            # 准备更新数据
            update_data = provider.dict()
            provider_id = update_data.get('id')

            # 验证ID
            if not provider_id:
                raise ValidationException("LLM Provider ID is missing")

            # 执行更新
            updated_provider = provider_service.update_llm_provider(update_data)
            if not updated_provider:
                raise NotFoundException(f"LLM Provider with ID {provider_id} not found")

            result = updated_provider.to_dict()
            return ApiResponse(
                status=200,
                message="success",
                data=result
            )
        except ValidationException as e:
            raise
        except NotFoundException as e:
            raise
        except Exception as e:
            logger.error(f"Error updating LLM provider: {str(e)}", exc_info=True)
            raise DatabaseException("Failed to update LLM provider") from e

    async def delete_llm_provider(
            self,
            provider_param: Dict
    ):
        """删除LLM提供者配置"""
        try:
            provider_id = provider_param.get('id')
            if not provider_id:
                raise ValidationException("LLM Provider ID is missing")

            # 执行删除
            deleted_count = provider_service.delete_llm_provider(provider_param)
            if deleted_count == 0:
                raise NotFoundException(f"LLM Provider with ID {provider_id} not found")

            return ApiResponse(
                status=200,
                message="success",
                data={"deleted_count": deleted_count}
            )
        except ValidationException as e:
            raise
        except NotFoundException as e:
            raise
        except Exception as e:
            logger.error(f"Error deleting LLM provider: {str(e)}", exc_info=True)
            raise DatabaseException("Failed to delete LLM provider") from e

    async def get_llm_provider(
            self,
            provider_param: Dict
    ):
        """获取特定LLM提供者详情"""
        try:
            provider_id = provider_param.get('id')
            provider_list = provider_service.find_llm_provider_by_param(provider_param)

            if not provider_list:
                raise NotFoundException(f"LLM Provider with ID {provider_id} not found")

            return ApiResponse(
                status=200,
                message="success",
                data=provider_list[0].to_dict()
            )
        except NotFoundException as e:
            raise
        except Exception as e:
            logger.error(f"Error getting LLM provider: {str(e)}", exc_info=True)
            raise DatabaseException("Failed to retrieve LLM provider") from e

    def _to_dict(self, obj):
        """转换对象ID为字符串"""
        if 'id' in obj:
            obj['id'] = str(obj.get('id'))
        if '_id' in obj:
            obj['_id'] = str(obj.get('_id'))
        return obj
