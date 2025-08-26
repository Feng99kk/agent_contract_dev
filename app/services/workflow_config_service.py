from typing import Dict, List, Optional, Any
from bson.objectid import ObjectId
import datetime
import logging
from mongoengine import Q
from app.models import WorkflowConfig

logger = logging.getLogger(__name__)


class WorkflowConfigService:
    """工作流配置服务类，封装工作流相关的数据库操作"""

    def __init__(self):
        # 可以在这里初始化一些服务级别的配置或依赖
        pass

    def _build_query(self,params: Dict[str, Any]) -> Q:
        """构建查询条件的私有辅助函数，减少重复代码"""
        query = Q()
        if params.get('name'):
            query &= Q(name=params['name'])
        if params.get('parent_id'):
            query &= Q(parent_id=ObjectId(params['parent_id']))
        if params.get('id'):
            query &= Q(id=ObjectId(params['id']))
        return query


    def find_workflow_config_by_param(self,params: Dict[str, Any]) -> List[WorkflowConfig]:
        """根据参数查询工作流配置列表"""
        logger.info("查询工作流配置: find_workflow_config_by_param")
        try:
            query = self._build_query(params)
            logger.info(f"查询条件: {query}")
            return WorkflowConfig.objects(query)
        except Exception as e:
            logger.error(f"查询工作流配置失败: {str(e)}", exc_info=True)
            raise


    def query_workflow_config_list(self,workflow_config_model: Dict[str, Any]) -> List[WorkflowConfig]:
        """查询工作流配置列表（按父ID筛选）"""
        query = Q()
        if workflow_config_model.get('id'):
            query &= Q(parent_id=ObjectId(workflow_config_model['id']))

        logger.info(f"查询条件: {query}")
        return WorkflowConfig.objects(query).all()


    def save_workflow_config(self,config_data: Dict[str, Any]) -> WorkflowConfig:
        """保存新的工作流配置"""
        logger.info("保存新工作流配置")
        try:
            # 使用get方法简化字段赋值，减少冗余判断
            workflow = WorkflowConfig(
                id=ObjectId(),
                parent_id=ObjectId(config_data['parent_id']) if config_data.get('parent_id') else None,
                name=config_data.get('name', 'Unnamed Workflow'),
                nodes=config_data.get('nodes', []),
                edges=config_data.get('edges', []),
                position=config_data.get('position', {}),
                zoom=config_data.get('zoom', 1.0),
                viewport=config_data.get('viewport', {}),
                created_time=datetime.datetime.utcnow(),  # 使用UTC时间更规范
                description=config_data.get('description', ''),
                created_by=config_data.get('created_by')  # 确保创建者信息被保存
            )

            workflow.save(force_insert=True)
            logger.info(f"工作流保存成功! ID: {workflow.id}")
            return workflow
        except Exception as e:
            logger.error(f"保存工作流配置失败: {str(e)}", exc_info=True)
            raise


    def update_workflow_config(self,update_data: Dict[str, Any]) -> Optional[WorkflowConfig]:
        """更新工作流配置（通过ID定位）"""
        logger.info(f"更新工作流配置: {update_data.get('id')}")

        # 验证必要参数
        workflow_id = update_data.get('id')
        if not workflow_id:
            logger.warning("更新失败: 缺少_id参数")
            raise ValueError("更新数据必须包含id")

        try:
            # 按ID查询单条记录（ID唯一，无需循环）
            workflow = WorkflowConfig.objects(Q(id=ObjectId(workflow_id))).first()
            if not workflow:
                logger.warning(f"未找到ID为{workflow_id}的工作流配置")
                return None

            # 定义可更新的字段映射，减少重复判断
            update_fields = {
                'parent_id': lambda v: ObjectId(v) if v else None,
                'name': lambda v: v,
                'zoom': lambda v: v,
                'position': lambda v: v,
                'viewport': lambda v: v,
                'nodes': lambda v: v,
                'edges': lambda v: v,
                'version': lambda v: v,
                'description': lambda v: v,
                'updated_by': lambda v: v,
                'updated_time': lambda _: datetime.datetime.utcnow()  # 自动更新时间
            }

            # 批量更新字段
            for field, processor in update_fields.items():
                if field in update_data:
                    setattr(workflow, field, processor(update_data[field]))

            workflow.save()
            logger.info(f"工作流配置更新成功: {workflow_id}")
            return workflow
        except Exception as e:
            logger.error(f"更新工作流配置失败: {str(e)}", exc_info=True)
            raise


    def delete_workflow_config(self,delete_params: Dict[str, Any]) -> int:
        """删除工作流配置（通过ID）"""
        logger.info("删除工作流配置")

        # 验证必要参数
        workflow_id = delete_params.get('id')
        if not workflow_id:
            logger.warning("删除失败: 缺少id参数")
            raise ValueError("删除数据必须包含id")

        try:
            # 按ID查询并删除（返回删除数量）
            query = Q(id=ObjectId(workflow_id))
            deleted_count = WorkflowConfig.objects(query).delete()

            if deleted_count == 0:
                logger.warning(f"未找到ID为{workflow_id}的工作流配置，删除失败")
            else:
                logger.info(f"工作流配置删除成功: {workflow_id}，共删除{deleted_count}条记录")

            return deleted_count
        except Exception as e:
            logger.error(f"删除工作流配置失败: {str(e)}", exc_info=True)
            raise
