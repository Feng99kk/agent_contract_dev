from fastapi import Depends, status
from typing import Dict, Any
from bson.objectid import ObjectId

from .base_router import BaseRouter
from ..dependencies import get_db
from ..services.workflow_config_service import WorkflowConfigService
from ..schemas.workflow_config import WorkflowConfigCreate,WorkflowConfigUpdate
from ..schemas.common import ApiResponse
from ..utils.db_utils import paginate_query
from ..exceptions import (
    NotFoundException,
    DatabaseException,
    ValidationException
)
import logging

logger = logging.getLogger(__name__)
config_service = WorkflowConfigService()
class WorkflowConfigRouter(BaseRouter):
    def __init__(self):
        logger.info("Initializing WorkflowConfigRouter")
        super().__init__()
        self.router = self._register_routes()
    def _register_routes(self):
        """注册所有路由处理方法"""
        # 分页查询工作流配置列表
        self.router.post(
            "/queryWorkflowConfigList",
            response_model=ApiResponse,
            summary="分页查询工作流配置列表",
            description="分页查询系统中已配置的工作流列表，支持按名称、创建时间、状态等条件筛选",
            tags=["工作流配置管理"]
        )(self.query_workflow_config_list)

        # 按参数查询工作流配置
        self.router.post(
            "/findWorkflowConfigByParam",
            response_model=ApiResponse,
            summary="按参数查询工作流配置",
            description="根据指定参数（如配置ID、名称、类型）查询匹配的工作流配置信息",
            tags=["工作流配置管理"]
        )(self.find_workflow_config_by_param)

        # 保存工作流配置
        self.router.post(
            "/saveWorkflowConfig",
            response_model=ApiResponse,
            status_code=status.HTTP_201_CREATED,
            summary="保存工作流配置",
            description="创建新的工作流配置，包括节点定义、流转规则、参数设置等信息",
            tags=["工作流配置管理"]
        )(self.save_workflow_config)

        # 更新工作流配置
        self.router.post(
            "/updateWorkflowConfig",
            response_model=ApiResponse,
            summary="更新工作流配置",
            description="修改已有的工作流配置信息，如节点参数、执行顺序、触发条件等",
            tags=["工作流配置管理"]
        )(self.update_workflow_config)

        # 删除工作流配置
        self.router.post(
            "/deleteWorkflowConfig",
            response_model=ApiResponse,
            summary="删除工作流配置",
            description="根据配置ID删除对应的工作流配置，删除后相关工作流无法执行",
            tags=["工作流配置管理"]
        )(self.delete_workflow_config)

        # 获取工作流配置详情
        self.router.post(
            "/getWorkflowConfig",
            response_model=ApiResponse,
            summary="获取工作流配置详情",
            description="根据配置ID查询工作流的完整配置信息，包括节点详情、关联资源等",
            tags=["工作流配置管理"]
        )(self.get_workflow_config)

        return self.router

    def build_param(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """构建查询参数的辅助函数"""
        params = {}
        if data.get('name'):
            params['name'] = data.get('name')
        if data.get('id'):
            params['id'] = ObjectId(data.get('id'))
        if data.get('parent_id'):
            params['parent_id'] = ObjectId(data.get('parent_id'))
        return params

    async def query_workflow_config_list(
            self,
            data: Dict[str, Any],
            db=Depends(get_db)
    ):
        """分页查询工作流配置列表"""
        try:
            logger.info("call query_workflow_config_list")

            # 处理分页参数
            ui_page = data.get('page', {})
            params = self.build_param(data)

            # 获取分页数据
            queryset, ui_page = paginate_query('workflow_config', ui_page, params)
            logger.info(f"queryset:{queryset}")            # 处理子节点
            # for row in queryset:
            #     children = config_service.query_workflow_config_list(row)
            #     if children:
            #         row["children"] = [child.to_dict() for child in children]
            #
            # # 转换为字典列表并返回结果
            dict_list = [self._to_dict(item) for item in queryset]
            return ApiResponse(
                status=200,
                message="success",
                data=dict_list,
                page= ui_page
            )
        except Exception as e:
            logger.error(f"Error querying workflow config list: {str(e)}", exc_info=True)
            raise DatabaseException("Failed to query workflow config list") from e

    async def find_workflow_config_by_param(
            self,
            data: Dict[str, Any]
    ):
        """根据参数查询工作流配置"""
        try:
            queryset = config_service.find_workflow_config_by_param(data)
            dict_list = [obj.to_dict() for obj in queryset]
            # logger.info(f"查询结果: {dict_list}")
            return ApiResponse(
                status = 200,
                message = "success",
                data = dict_list  # data字段填充工作流详情
            )
        except Exception as e:
            logger.error(f"Error finding workflow config by param: {str(e)}", exc_info=True)
            raise DatabaseException("Failed to find workflow config by parameters") from e

    async def save_workflow_config(
            self,
            config: WorkflowConfigCreate
    ) :
        """保存新的工作流配置"""
        try:
            if logger.isEnabledFor(logging.DEBUG):
                logger.info("call save_workflow_config")

            # 添加创建者信息
            config_data = config.dict()
            # config_data['created_by'] = current_user.username
            # logger.info(f"config data: {config_data}")
            workflow = config_service.save_workflow_config(config_data)
            # logger.info(f"插入数据: {workflow}")
            result = workflow.to_dict()
            # response = WorkflowConfigResponse(result)
            logger.info(f"工作流保存成功，返回结果: {result}")  # 日志输出结果便于调试
            # 构造统一格式响应
            return ApiResponse(
                status=200,
                message="success",
                data=result  # data字段填充工作流详情
            )

            # return result
        except Exception as e:
            logger.error(f"Error saving workflow config: {str(e)}", exc_info=True)
            raise DatabaseException("Failed to save workflow config") from e

    async def update_workflow_config(
            self,
            config: WorkflowConfigUpdate
    ):
        """更新工作流配置"""
        try:
            # 准备更新数据
            update_data = config.dict()
            config_id = update_data['id']
            # 验证ID
            if not config_id:
                raise ValidationException("Workflow ID is missing")

            # update_data['updated_by'] = current_user.username

            # 执行更新
            updated_config = config_service.update_workflow_config(update_data)
            if not updated_config:
                raise NotFoundException(f"Workflow config with ID {config_id} not found")

            result = updated_config.to_dict()
            # 构造统一格式响应
            return ApiResponse(
                status=200,
                message="success",
                data=result  # data字段填充工作流详情
            )
        except ValidationException as e:
            raise
        except NotFoundException as e:
            raise
        except Exception as e:
            logger.error(f"Error updating workflow config: {str(e)}", exc_info=True)
            raise DatabaseException("Failed to update workflow config") from e

    async def delete_workflow_config(
            self,
            config_param: Dict
    ):
        """删除工作流配置"""
        try:
            config_id = config_param['id']
            if not config_id:
                raise ValidationException("Workflow ID is missing")

            # 执行删除
            deleted_count = config_service.delete_workflow_config(config_param)
            if deleted_count == 0:
                raise NotFoundException(f"Workflow config with ID {config_id} not found")

            # 构造统一格式响应
            return ApiResponse(
                status=200,
                message="success",
                data={"deleted_count": deleted_count}  # data字段填充工作流详情
            )
        except ValidationException as e:
            raise
        except NotFoundException as e:
            raise
        except Exception as e:
            logger.error(f"Error deleting workflow config: {str(e)}", exc_info=True)
            raise DatabaseException("Failed to delete workflow config") from e

    async def get_workflow_config(
            self,
            config_param: Dict
    ):
        """获取特定工作流配置详情"""
        try:
            config_id = config_param['id']
            workflow_list = config_service.find_workflow_config_by_param(config_param)

            if not workflow_list:
                raise NotFoundException(f"Workflow config with ID {config_id} not found")

            # return workflow_list[0].to_dict()
            return ApiResponse(
                status=200,
                message="success",
                data=workflow_list[0].to_dict()  # data字段填充工作流详情
            )
        except NotFoundException as e:
            raise
        except Exception as e:
            logger.error(f"Error getting workflow config: {str(e)}", exc_info=True)
            raise DatabaseException("Failed to retrieve workflow config") from e

    def _to_dict(self,obj):
        if 'id' in obj:
            obj['id'] = str(obj.get('id'))
        if '_id' in obj:
            obj['_id'] = str(obj.get('_id'))
        if 'parent_id' in obj:
            obj['parent_id'] = str(obj.get('parent_id'))
        return obj