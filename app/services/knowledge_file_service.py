from typing import Dict, List, Optional, Any
from bson.objectid import ObjectId
import datetime
import logging
from mongoengine import Q
from app.models import KnowledgeFile

logger = logging.getLogger(__name__)


class KnowledgeFileService:
    """知识文件服务类，封装知识文件相关的数据库操作"""

    def __init__(self):
        # 初始化服务
        pass

    def _build_query(self, params: Dict[str, Any]) -> Q:
        """构建查询条件的私有辅助函数"""
        query = Q()
        if params.get('id'):
            query &= Q(id=ObjectId(params['id']))
        if params.get('file_name'):
            query &= Q(file_name=params['file_name'])
        if params.get('file_type'):
            query &= Q(file_type=params['file_type'])
        if params.get('status') is not None:
            query &= Q(status=params['status'])
        # 可根据需要添加更多查询条件
        return query

    def find_knowledge_file_by_param(self, params: Dict[str, Any]) -> List[KnowledgeFile]:
        """根据参数查询知识文件列表"""
        logger.info("查询知识文件: find_knowledge_file_by_param")
        try:
            query = self._build_query(params)
            logger.info(f"查询条件: {query}")
            return KnowledgeFile.objects(query)
        except Exception as e:
            logger.error(f"查询知识文件失败: {str(e)}", exc_info=True)
            raise

    def save_knowledge_file(self, model_param: Dict[str, Any]) -> KnowledgeFile:
        """保存新的知识文件"""
        logger.info("保存新知识文件")
        try:
            # 使用get方法简化字段赋值，设置合理默认值
            knowledge_file = KnowledgeFile(
                id=ObjectId(),
                file_name=model_param.get('file_name', ''),
                file_type=model_param.get('file_type', ''),
                minio_path=model_param.get('minio_path', ''),
                chunk_strategy=model_param.get('chunk_strategy', []),
                status=model_param.get('status', ''),
                description=model_param.get('description', ''),
                created_by=model_param.get('created_by'),
                updated_by=model_param.get('updated_by'),
                created_time=datetime.datetime.utcnow(),  # 使用UTC时间更规范
                updated_time=datetime.datetime.utcnow()
            )

            knowledge_file.save(force_insert=True)
            logger.info(f"知识文件保存成功! ID: {knowledge_file.id}")
            return knowledge_file
        except Exception as e:
            logger.error(f"保存知识文件失败: {str(e)}", exc_info=True)
            raise

    def update_knowledge_file(self, update_data: Dict[str, Any]) -> Optional[KnowledgeFile]:
        """更新知识文件（通过ID定位）"""
        logger.info(f"更新知识文件: {update_data.get('id')}")

        # 验证必要参数
        fileid = update_data.get('id')
        if not fileid:
            logger.warning("更新失败: 缺少id参数")
            raise ValueError("更新数据必须包含id")

        try:
            # 按ID查询单条记录
            knowledge_file = KnowledgeFile.objects(Q(id=ObjectId(fileid))).first()
            if not knowledge_file:
                logger.warning(f"未找到ID为{fileid}的知识文件")
                return None

            # 定义可更新的字段映射
            update_fields = {
                'file_name': lambda v: v,
                'file_type': lambda v: v,
                'minio_path': lambda v: v,
                'chunk_strategy': lambda v: v,
                'status': lambda v: v,
                'description': lambda v: v,
                '__v': lambda v: v,
                'updated_by': lambda v: v,
                'updated_time': lambda _: datetime.datetime.utcnow()  # 自动更新时间
            }

            # 批量更新字段
            for field, processor in update_fields.items():
                if field in update_data:
                    setattr(knowledge_file, field, processor(update_data[field]))

            knowledge_file.save()
            logger.info(f"知识文件更新成功: {fileid}")
            return knowledge_file
        except Exception as e:
            logger.error(f"更新知识文件失败: {str(e)}", exc_info=True)
            raise

    def delete_knowledge_file(self, delete_params: Dict[str, Any]) -> int:
        """删除知识文件（通过ID）"""
        logger.info("删除知识文件")

        # 验证必要参数
        fileid = delete_params.get('id')
        if not fileid:
            logger.warning("删除失败: 缺少id参数")
            raise ValueError("删除数据必须包含id")

        try:
            # 按ID查询并删除（返回删除数量）
            query = Q(id=ObjectId(fileid))
            deleted_count = KnowledgeFile.objects(query).delete()

            if deleted_count == 0:
                logger.warning(f"未找到ID为{fileid}的知识文件，删除失败")
            else:
                logger.info(f"知识文件删除成功: {fileid}，共删除{deleted_count}条记录")

            return deleted_count
        except Exception as e:
            logger.error(f"删除知识文件失败: {str(e)}", exc_info=True)
            raise
