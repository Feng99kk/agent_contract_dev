from fastapi import Depends, status, UploadFile, File, Form
from typing import Dict, Any, List, Optional
from bson.objectid import ObjectId
from datetime import datetime, timedelta
import logging
import uuid
import re
import os
import json

from .base_router import BaseRouter
from ..dependencies import get_db
from ..services.vanna_training_service import VannaTrainingService
from ..schemas.training_file import TrainingFileCreate, TrainingFileUpdate
from ..schemas.common import ApiResponse
from ..utils.db_utils import paginate_query
from ..utils.minio_client import MinioClient
from ..api.vanna.custom_vanna import CustomVanna
from ..config import settings
from ..enums.web_enum import WebEnum
from ..exceptions import (
    NotFoundException,
    DatabaseException,
    ValidationException
)

logger = logging.getLogger(__name__)
minio_client = MinioClient()
training_service = VannaTrainingService()


class VannaTrainingRouter(BaseRouter):
    def __init__(self):
        logger.info("Initializing VannaTrainingRouter")
        super().__init__()
        self.router = self._register_routes()

    def _register_routes(self):
        """注册所有路由处理方法"""
        # 上传训练文件
        self.router.post(
            "/uploadFile",
            response_model=ApiResponse,
            status_code=status.HTTP_201_CREATED,
            summary="上传训练文件",
            description="上传模型训练所需的文件（如CSV、TXT等格式的训练数据）",
            tags=["模型训练管理"]
        )(self.upload_file)

        # 执行模型训练
        self.router.post(
            "/runTraining",
            response_model=ApiResponse,
            summary="执行模型训练",
            description="基于已上传的训练文件启动模型训练任务，支持指定训练参数和模型配置",
            tags=["模型训练管理"]
        )(self.run_training)

        # 分页查询训练文件列表
        self.router.post(
            "/queryTrainingFilesList",
            response_model=Dict[str, Any],
            summary="分页查询训练文件列表",
            description="分页查询系统中已上传的训练文件，支持按文件名、类型、上传时间等条件筛选",
            tags=["训练文件管理"]
        )(self.query_training_files_list)

        # 按参数查询训练文件
        self.router.post(
            "/findTrainingFilesByParam",
            response_model=Dict[str, Any],
            summary="按参数查询训练文件",
            description="根据指定参数（如文件ID、名称、类型）查询匹配的训练文件信息",
            tags=["训练文件管理"]
        )(self.find_training_files_by_param)

        # 保存训练文件信息
        self.router.post(
            "/saveTrainingFiles",
            response_model=ApiResponse,
            status_code=status.HTTP_201_CREATED,
            summary="保存训练文件信息",
            description="创建新的训练文件记录（通常与文件上传操作配合使用）",
            tags=["训练文件管理"]
        )(self.save_training_files)

        # 更新训练文件信息
        self.router.post(
            "/updateTrainingFiles",
            response_model=ApiResponse,
            summary="更新训练文件信息",
            description="修改训练文件的元数据（如文件名、描述、标签、训练用途等）",
            tags=["训练文件管理"]
        )(self.update_training_files)

        # 删除训练文件
        self.router.post(
            "/deleteTrainingFiles",
            response_model=ApiResponse,
            summary="删除训练文件",
            description="根据文件ID删除训练文件及其关联的元数据记录",
            tags=["训练文件管理"]
        )(self.delete_training_files)

        return self.router

    def build_param(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """构建查询参数的辅助函数"""
        params = {}
        if data.get('collection_name'):
            params['collection_name'] = data.get('collection_name')
        if data.get('id'):
            params['id'] = ObjectId(data.get('id'))
        if data.get('parent_id'):
            params['parent_id'] = ObjectId(data.get('parent_id'))
        return params

    def build_condition_params(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """构建带条件的查询参数"""
        query = {}
        cn_key = data.get("collection_name")
        if cn_key is not None:
            query["collection_name"] = {"$regex": cn_key, "$options": "i"}
        file_name = data.get("file_name")
        if file_name is not None:
            query["file_name"] = {"$regex": file_name, "$options": "i"}
        logger.info(f"Query: {query}")
        return query

    def _to_dict(self, obj: Any) -> Any:
        """将MongoDB查询结果转换为可JSON序列化的字典"""
        if isinstance(obj, dict):
            result = {}
            for k, v in obj.items():
                # 处理ObjectId
                if isinstance(v, ObjectId):
                    result[k] = str(v)
                # 处理datetime
                elif isinstance(v, datetime):
                    result[k] = v.isoformat()  # 转换为ISO格式字符串
                # 递归处理嵌套字典/列表
                elif isinstance(v, (dict, list)):
                    result[k] = self._to_dict(v)
                else:
                    result[k] = v
            return result
        elif isinstance(obj, list):
            return [self._to_dict(item) for item in obj]
        else:
            return obj

    async def upload_file(
            self,
            file: UploadFile = File(...),
    ):
        """处理文件上传并保存到MinIO"""
        try:
            # 验证文件
            if not file:
                raise ValidationException("未提供文件")

            # 验证文件大小（可选）
            # if file.size > settings.MAX_UPLOAD_SIZE:
            #     raise ValidationException(f'文件大小超过限制({settings.MAX_UPLOAD_SIZE // 1024 // 1024}MB)')

            # 1. 净化文件名（防止路径注入和特殊字符）
            safe_filename = re.sub(r'[^\w\-.]', '_', file.filename)

            # 2. 生成唯一文件名（避免冲突）
            file_base, file_ext = os.path.splitext(safe_filename)
            unique_suffix = uuid.uuid4().hex[:8]
            minio_filename = f"{file_base}_{unique_suffix}{file_ext}"
            logger.info(f"file_base,file_ext,minio_filename: {file_base, file_ext, minio_filename}")

            # 3. 上传到MinIO
            stored_name = minio_client.upload_file(
                file_object=file.file,
                original_name=safe_filename,
                minio_object_name=minio_filename
            )

            # 4. 生成访问URL（有效期7天）
            file_url = minio_client.get_presigned_url(
                object_name=stored_name,
                expires_in=timedelta(7)
            )

            # 5. 返回结果
            return ApiResponse(
                status=200,
                message="success",
                data={
                    'original_filename': file.filename,
                    'stored_filename': stored_name,
                    'file_url': file_url,
                    'file_size': file.size,
                    'content_type': file.content_type or 'application/octet-stream'
                }
            )

        except ValidationException as e:
            raise
        except Exception as e:
            logger.error(f"文件上传失败: {str(e)}", exc_info=True)
            raise DatabaseException(f"文件上传失败: {str(e)}") from e

    async def run_training(
            self,
            data: Dict[str, Any]
    ):
        """执行训练"""
        try:
            collection_name = data.get('collection_name')
            logger.info(f"collection_name: {collection_name}")

            if not collection_name:
                logger.warning("集合文档collection_name is missing")
                raise ValidationException("集合文档collection_name is missing")

            queryset = training_service.find_training_files_by_param(data)
            logger.info(f"查询当前集合的数据：{queryset}")

            result = self._run_train_data(queryset, collection_name)
            logger.info(f"得到训练完的结果：{result}")

            # 更新训练状态
            for row in queryset:
                if row.is_directory:
                    update_obj = row.to_dict()
                    update_obj['status'] = '已训练'
                    logger.info("更新状态已训练：{}".format(update_obj))
                    training_service.update_training_files(update_obj)

            return ApiResponse(
                status=200,
                message="success",
                data=result
            )
        except ValidationException as e:
            raise
        except Exception as e:
            logger.error(f"训练数据失败: {str(e)}", exc_info=True)
            raise DatabaseException(f"训练数据失败: {str(e)}") from e

    async def query_training_files_list(
            self,
            data: Dict[str, Any]
    ):
        """分页查询训练文件列表"""
        try:
            logger.info("call query_training_files_list")

            # 处理分页参数
            ui_page = data.get('page', {})
            params = self.build_condition_params(data)

            # 获取分页数据
            queryset, ui_page = paginate_query('training_files', ui_page, params)
            logger.info(f"query data: {len(queryset)}")

            # 处理子节点
            for row in queryset:
                query_param = {'parent_id': str(row.get("_id"))}
                logger.info(f"row_id: {query_param}")

                children = training_service.find_training_files_by_param(query_param)
                logger.info(f"children: {len(children)}")

                if children:
                    children_dict_list = [sub_obj.to_dict() for sub_obj in children]
                    row["children"] = children_dict_list
                    logger.info(f"children: {row}")

            # 转换为字典列表并过滤目录
            dict_list = [self._to_dict(obj) for obj in queryset if obj.get("is_directory") is True]
            logger.info(f"to_dict from data: {dict_list}")

            return ApiResponse(
                status=200,
                message="success",
                data=dict_list,
                page=ui_page
            )
        except Exception as e:
            logger.error(f"查询训练数据失败: {str(e)}", exc_info=True)
            raise DatabaseException(f"查询训练数据失败: {str(e)}") from e

    async def find_training_files_by_param(
            self,
            data: Dict[str, Any]
    ):
        """根据参数查询训练文件"""
        try:
            logger.info("call find_training_files_by_param")
            queryset = training_service.find_training_files_by_param(data)
            dict_list = [obj.to_dict() for obj in queryset]
            return ApiResponse(
                status=200,
                message="success",
                data=dict_list  # data字段填充工作流详情
            )
        except Exception as e:
            logger.error(f"查询训练文件失败: {str(e)}", exc_info=True)
            raise DatabaseException(f"查询训练文件失败: {str(e)}") from e

    async def save_training_files(
            self,
            file: TrainingFileCreate
    ):
        """保存训练文件"""
        try:
            if logger.isEnabledFor(logging.DEBUG):
                logger.info("call save_training_files")

            file_data = file.dict()
            training_file = training_service.save_training_files(file_data)
            logger.info(f"插入数据: {training_file}")

            return ApiResponse(
                status=200,
                message="success",
                data=training_file.to_dict()
            )
        except Exception as e:
            logger.error(f"保存训练文件失败: {str(e)}", exc_info=True)
            raise DatabaseException(f"保存训练文件失败: {str(e)}") from e

    async def update_training_files(
            self,
            file: TrainingFileUpdate
    ):
        """更新训练文件"""
        try:
            update_data = file.dict()
            file_id = update_data.get('id')

            if not file_id:
                raise ValidationException("训练文件ID缺失")

            training_service.update_training_files(update_data)
            return ApiResponse(
                status=200,
                message="success"
            )
        except ValidationException as e:
            raise
        except Exception as e:
            logger.error(f"更新训练文件失败: {str(e)}", exc_info=True)
            raise DatabaseException(f"更新训练文件失败: {str(e)}") from e

    async def delete_training_files(
            self,
            data: Dict[str, Any]
    ):
        """删除训练文件"""
        try:
            file_id = data.get('id')
            if not file_id:
                raise ValidationException("训练文件ID缺失")

            training_service.delete_training_files(data)
            return ApiResponse(
                status=200,
                message="success"
            )
        except ValidationException as e:
            raise
        except Exception as e:
            logger.error(f"删除训练文件失败: {str(e)}", exc_info=True)
            raise DatabaseException(f"删除训练文件失败: {str(e)}") from e

    def _run_train_data(self, data_list: list, collection_knowledge: str) -> Any:
        """运行训练数据"""
        # 创建Vanna实例
        vanna_instance = self._init_vanna(collection_knowledge)

        # 如果实例创建成功，执行训练
        if vanna_instance:
            logger.info("Vanna初始化完成，开始训练数据...")
            data_count = self._train_from_minio(vanna_instance, data_list)
            training_data = [data_count]
            return training_data
        else:
            logger.error("Vanna初始化失败，无法训练")
            raise DatabaseException("Vanna初始化失败，无法训练")

    def _train_from_minio(
            self,
            vanna_instance: CustomVanna,
            data_list: list
    ) -> int:
        """从MinIO加载训练数据"""
        if not vanna_instance:
            logger.error("无法训练: Vanna实例未初始化")
            raise ValidationException("无法训练: Vanna实例未初始化")

        trained_count = 0

        for data in data_list:
            # file_type = data.get('file_type')
            # object_name = data.get('file_name')  # MinIO中的对象路径
            file_type = data.file_type
            object_name = data.file_name  # MinIO中的对象路径

            if file_type not in ['ddl', 'document', 'sql_pair']:
                continue

            try:
                # 从MinIO获取文件流
                response = minio_client.get_object(object_name)
                content_bytes = response.read()
                response.close()
                response.release_conn()

                # 将字节流解码为字符串
                content = content_bytes.decode('utf-8')

                if file_type == 'ddl':
                    if vanna_instance.add_ddl(content):
                        trained_count += 1

                elif file_type == 'document':
                    if vanna_instance.add_documentation(content):
                        trained_count += 1

                elif file_type == 'sql_pair':
                    try:
                        pairs = json.loads(content)
                        for pair in pairs:
                            if isinstance(pair, dict) and "question" in pair and "sql" in pair:
                                if vanna_instance.add_question_sql(pair["question"], pair["sql"]):
                                    trained_count += 1
                    except json.JSONDecodeError as e:
                        logger.error(f"JSON解析失败: {object_name} - {str(e)}")

            except Exception as e:
                logger.error(f"处理文件失败: {object_name} - {str(e)}")

        logger.info(
            f"训练完成，添加了 {trained_count} 条记录，知识库中共有 {vanna_instance.get_knowledge_count()} 条记录")
        return trained_count

    def _init_vanna(self, collection_knowledge: str) -> Optional[CustomVanna]:
        """初始化自定义Vanna实例"""
        try:
            # 创建实例
            vanna = CustomVanna(
                llm_model=settings.LLM_MODEL,
                embedding_model=settings.EMBEDDING_MODEL,
                ollama_base_url=settings.OLLAMA_BASE_URL,
                vanna_knowledge=collection_knowledge
            )
            logger.info("Vanna实例创建成功")
            return vanna
        except Exception as e:
            logger.error(f"初始化Vanna失败: {str(e)}")
            return None
