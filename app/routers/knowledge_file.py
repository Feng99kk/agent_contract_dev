from fastapi import Depends, status
from typing import Dict, Any
from bson.objectid import ObjectId

from .base_router import BaseRouter
from ..dependencies import get_db
from ..services.knowledge_file_service import KnowledgeFileService
from ..schemas.knowledge_file import KnowledgeFileCreate, KnowledgeFileUpdate
from ..schemas.common import ApiResponse
from ..utils.db_utils import paginate_query
from ..exceptions import (
    NotFoundException,
    DatabaseException,
    ValidationException
)
import logging

logger = logging.getLogger(__name__)
file_service = KnowledgeFileService()


class KnowledgeFileRouter(BaseRouter):
    def __init__(self):
        logger.info("Initializing KnowledgeFileRouter")
        super().__init__()
        self.router = self._register_routes()

    def _register_routes(self):
        """注册所有路由处理方法并添加Swagger文档注解"""
        # 分页查询知识文件列表
        self.router.post(
            "/queryKnowledgeFileList",
            response_model=ApiResponse,
            summary="分页查询知识文件列表",
            description="分页查询系统中已上传的知识文件列表，支持按文件名、类型、上传时间等条件筛选",
            tags=["知识管理"]
        )(self.query_knowledge_file_list)

        # 按参数查询知识文件
        self.router.post(
            "/findKnowledgeFileByParam",
            response_model=ApiResponse,
            summary="按参数查询知识文件",
            description="根据指定参数（如文件ID、文件名、文件类型）查询匹配的知识文件信息",
            tags=["知识管理"]
        )(self.find_knowledge_file_by_param)

        # 保存知识文件
        self.router.post(
            "/saveKnowledgeFile",
            response_model=ApiResponse,
            status_code=status.HTTP_201_CREATED,
            summary="保存知识文件信息",
            description="创建新的知识文件记录（通常与文件上传配合使用）",
            tags=["知识管理"]
        )(self.save_knowledge_file)

        # 更新知识文件
        self.router.post(
            "/updateKnowledgeFile",
            response_model=ApiResponse,
            summary="更新知识文件信息",
            description="修改知识文件的元数据（如文件名、描述、标签等）",
            tags=["知识管理"]
        )(self.update_knowledge_file)

        # 删除知识文件
        self.router.post(
            "/deleteKnowledgeFile",
            response_model=ApiResponse,
            summary="删除知识文件",
            description="根据文件ID删除知识文件及其关联的文档片段",
            tags=["知识管理"]
        )(self.delete_knowledge_file)

        # 获取知识文件详情
        self.router.post(
            "/getKnowledgeFile",
            response_model=ApiResponse,
            summary="获取知识文件详情",
            description="根据文件ID查询知识文件的详细信息，包括元数据和关联的文档片段统计",
            tags=["知识管理"]
        )(self.get_knowledge_file)

        return self.router

    def build_param(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """构建查询参数的辅助函数"""
        params = {}
        if data.get('file_name'):
            params['file_name'] = data.get('file_name')
        if data.get('id'):
            params['id'] = ObjectId(data.get('id'))
        if data.get('file_type'):
            params['file_type'] = data.get('file_type')
        # 可以根据需要添加更多查询参数
        return params

    async def query_knowledge_file_list(
            self,
            data: Dict[str, Any],
            db=Depends(get_db)
    ):
        """分页查询知识文件列表"""
        try:
            if logger.isEnabledFor(logging.DEBUG):
                logger.info("call query_knowledge_file_list")

            # 处理分页参数
            ui_page = data.get('page', {})
            params = self.build_param(data)

            # 获取分页数据
            queryset, ui_page = paginate_query('knowledge_files', ui_page, params)

            # 转换为字典列表并返回结果
            dict_list = [self._to_dict(item) for item in queryset]
            return ApiResponse(
                status=200,
                message="success",
                data=dict_list,
                page=ui_page
            )
        except Exception as e:
            logger.error(f"Error querying knowledge file list: {str(e)}", exc_info=True)
            raise DatabaseException("Failed to query knowledge file list") from e

    async def find_knowledge_file_by_param(
            self,
            data: Dict[str, Any]
    ):
        """根据参数查询知识文件"""
        try:
            logger.info("call find_knowledge_file_by_param")
            queryset = file_service.find_knowledge_file_by_param(data)
            dict_list = [obj.to_dict() for obj in queryset]
            return ApiResponse(
                status=200,
                message="success",
                data=dict_list  # data字段填充工作流详情
            )
        except Exception as e:
            logger.error(f"Error finding knowledge file by param: {str(e)}", exc_info=True)
            raise DatabaseException("Failed to find knowledge file by parameters") from e

    async def save_knowledge_file(
            self,
            file: KnowledgeFileCreate
    ):
        """保存新的知识文件"""
        try:
            if logger.isEnabledFor(logging.DEBUG):
                logger.info("call save_knowledge_file")

            # 准备保存数据
            file_data = file.dict()
            knowledge_file = file_service.save_knowledge_file(file_data)

            result = knowledge_file.to_dict()
            logger.info(f"Knowledge file saved successfully, result: {result}")

            return ApiResponse(
                status=200,
                message="success",
                data=result
            )
        except Exception as e:
            logger.error(f"Error saving knowledge file: {str(e)}", exc_info=True)
            raise DatabaseException("Failed to save knowledge file") from e

    async def update_knowledge_file(
            self,
            file: KnowledgeFileUpdate
    ):
        """更新知识文件"""
        try:
            # 准备更新数据
            update_data = file.dict()
            fileid = update_data.get('id')

            # 验证ID
            if not fileid:
                raise ValidationException("Knowledge File ID is missing")

            # 执行更新
            updated_file = file_service.update_knowledge_file(update_data)
            if not updated_file:
                raise NotFoundException(f"Knowledge File with ID {fileid} not found")

            result = updated_file.to_dict()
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
            logger.error(f"Error updating knowledge file: {str(e)}", exc_info=True)
            raise DatabaseException("Failed to update knowledge file") from e

    async def delete_knowledge_file(
            self,
            file_param: Dict
    ):
        """删除知识文件"""
        try:
            fileid = file_param.get('id')
            if not fileid:
                raise ValidationException("Knowledge File ID is missing")

            # 执行删除
            deleted_count = file_service.delete_knowledge_file(file_param)
            if deleted_count == 0:
                raise NotFoundException(f"Knowledge File with ID {fileid} not found")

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
            logger.error(f"Error deleting knowledge file: {str(e)}", exc_info=True)
            raise DatabaseException("Failed to delete knowledge file") from e

    async def get_knowledge_file(
            self,
            file_param: Dict
    ):
        """获取特定知识文件详情"""
        try:
            fileid = file_param.get('id')
            file_list = file_service.find_knowledge_file_by_param(file_param)

            if not file_list:
                raise NotFoundException(f"Knowledge File with ID {fileid} not found")

            return ApiResponse(
                status=200,
                message="success",
                data=file_list[0].to_dict()
            )
        except NotFoundException as e:
            raise
        except Exception as e:
            logger.error(f"Error getting knowledge file: {str(e)}", exc_info=True)
            raise DatabaseException("Failed to retrieve knowledge file") from e

    def _to_dict(self, obj):
        """转换对象ID为字符串"""
        if 'id' in obj:
            obj['id'] = str(obj.get('id'))
        if '_id' in obj:
            obj['_id'] = str(obj.get('_id'))
        return obj
