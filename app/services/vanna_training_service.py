import logging
from typing import Dict, List, Optional, Any
from bson.objectid import ObjectId
import datetime
from mongoengine import Q
from app.models import TrainingFile

logger = logging.getLogger(__name__)


class VannaTrainingService:
    """Vanna训练服务类，封装训练文件相关的数据库操作"""

    def __init__(self):
        logger.info("Initializing VannaTrainingService")

    def _build_query(self, params: Dict[str, Any]) -> Q:
        """构建查询条件的私有辅助函数"""
        query = Q()

        if params.get('collection_name'):
            query &= Q(collection_name=params['collection_name'])

        if params.get('parent_id'):
            query &= Q(parent_id=ObjectId(params['parent_id']))

        if params.get('id'):
            query &= Q(id=ObjectId(params['id']))

        if params.get('file_type'):
            query &= Q(file_type=params['file_type'])

        if params.get('status'):
            query &= Q(status=params['status'])

        return query

    def find_training_files_by_param(self, params: Dict[str, Any]) -> List[TrainingFile]:
        """根据参数查询训练文件列表"""
        logger.info("查询训练文件: find_training_files_by_param")
        try:
            query = self._build_query(params)
            logger.info(f"查询条件: {query}")
            return TrainingFile.objects(query)
        except Exception as e:
            logger.error(f"查询训练文件失败: {str(e)}", exc_info=True)
            raise

    def query_training_files_list(self, params: Dict[str, Any]) -> List[TrainingFile]:
        """查询训练文件列表（按父ID筛选）"""
        logger.info("查询训练文件列表: query_training_files_list")
        try:
            query = Q()
            if params.get('id'):
                query &= Q(parent_id=ObjectId(params['id']))

            logger.info(f"查询条件: {query}")
            return TrainingFile.objects(query).all()
        except Exception as e:
            logger.error(f"查询训练文件列表失败: {str(e)}", exc_info=True)
            raise

    def save_training_files(self, data: Dict[str, Any]) -> TrainingFile:
        """保存新的训练文件"""
        logger.info("保存新训练文件")
        try:
            # 使用get方法简化字段赋值，设置合理默认值
            training_files = TrainingFile(
                id=ObjectId(),
                parent_id=ObjectId(data['parent_id']) if data.get('parent_id') else None,
                is_directory=data.get('is_directory', False),
                collection_name=data.get('collection_name', ''),
                minio_path=data.get('minio_path', ''),
                file_size=data.get('file_size', ''),
                file_extension=data.get('file_extension', ''),
                description=data.get('description', ''),
                file_name=data.get('file_name', ''),
                file_type=data.get('file_type', ''),
                status=data.get('status', ''),
                created_time=datetime.datetime.utcnow(),
                updated_time=datetime.datetime.utcnow()
            )

            training_files.save(force_insert=True)
            logger.info(f"训练文件保存成功! ID: {training_files.id}")
            return training_files
        except Exception as e:
            logger.error(f"保存训练文件失败: {str(e)}", exc_info=True)
            raise

    def update_training_files(self, update_data: Dict[str, Any]) -> Optional[List[TrainingFile]]:
        """更新训练文件（通过ID定位）"""
        file_id = update_data.get('id')
        logger.info(f"更新训练文件: {file_id}")

        # 验证必要参数
        if not file_id:
            logger.warning("更新失败: 缺少id参数")
            raise ValueError("更新数据必须包含id")

        try:
            # 按ID查询记录
            query = Q(id=ObjectId(file_id))
            training_files_list = TrainingFile.objects(query)

            if not training_files_list:
                logger.warning(f"未找到ID为{file_id}的训练文件")
                return None

            # 定义可更新的字段映射
            update_fields = {
                'parent_id': lambda v: ObjectId(v) if v else None,
                'is_directory': lambda v: v,
                'collection_name': lambda v: v,
                'minio_path': lambda v: v,
                'file_size': lambda v: v,
                'file_extension': lambda v: v,
                'description': lambda v: v,
                'file_name': lambda v: v,
                'file_type': lambda v: v,
                'status': lambda v: v,
                'version_no': lambda v: v,
                'updated_time': lambda _: datetime.datetime.utcnow()  # 自动更新时间
            }

            # 批量更新字段
            for training_file in training_files_list:
                for field, processor in update_fields.items():
                    if field in update_data:
                        setattr(training_file, field, processor(update_data[field]))

                training_file.save()

            logger.info(f"训练文件更新成功: {file_id}")
            return training_files_list
        except Exception as e:
            logger.error(f"更新训练文件失败: {str(e)}", exc_info=True)
            raise

    def delete_training_files(self, delete_params: Dict[str, Any]) -> int:
        """删除训练文件（通过ID）"""
        logger.info("删除训练文件")

        # 验证必要参数
        file_id = delete_params.get('id')
        if not file_id:
            logger.warning("删除失败: 缺少id参数")
            raise ValueError("删除数据必须包含id")

        try:
            # 按ID查询并删除（返回删除数量）
            query = Q(id=ObjectId(file_id))
            deleted_count = TrainingFile.objects(query).delete()

            if deleted_count == 0:
                logger.warning(f"未找到ID为{file_id}的训练文件，删除失败")
            else:
                logger.info(f"训练文件删除成功: {file_id}，共删除{deleted_count}条记录")

            return deleted_count
        except Exception as e:
            logger.error(f"删除训练文件失败: {str(e)}", exc_info=True)
            raise
