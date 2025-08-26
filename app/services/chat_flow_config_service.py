from typing import Dict, List, Optional, Any
from bson.objectid import ObjectId
import datetime
import logging
from mongoengine import Q
from app.models import ChatFlowConfig

logger = logging.getLogger(__name__)


class ChatFlowConfigService:
    """聊天流程配置服务类，封装流程配置相关的数据库操作"""

    def __init__(self):
        # 初始化服务
        pass

    def _build_query(self, params: Dict[str, Any]) -> Q:
        """构建查询条件的私有辅助函数"""
        query = Q()

        if params.get('name'):
            query &= Q(name=params['name'])

        if params.get('id'):
            query &= Q(id=ObjectId(params['id']))

        if params.get('version'):
            query &= Q(version=params['version'])

        # 可根据需要添加更多查询条件
        return query

    def find_chat_flow_config_by_param(self, params: Dict[str, Any]) -> List[ChatFlowConfig]:
        """根据参数查询聊天流程配置列表"""
        logger.info("查询聊天流程配置: find_chat_flow_config_by_param")
        try:
            query = self._build_query(params)
            logger.info(f"查询条件: {query}")
            return ChatFlowConfig.objects(query)
        except Exception as e:
            logger.error(f"查询聊天流程配置失败: {str(e)}", exc_info=True)
            raise

    def query_chat_flow_config_list(self, params: Dict[str, Any]) -> List[ChatFlowConfig]:
        """查询聊天流程配置列表"""
        logger.info("查询聊天流程配置列表: query_chat_flow_config_list")
        try:
            query = Q()
            if params.get('id'):
                query &= Q(id=ObjectId(params['id']))

            logger.info(f"查询条件: {query}")
            return ChatFlowConfig.objects(query).all()
        except Exception as e:
            logger.error(f"查询聊天流程配置列表失败: {str(e)}", exc_info=True)
            raise

    def save_chat_flow_config(self, config_data: Dict[str, Any]) -> ChatFlowConfig:
        """保存新的聊天流程配置"""
        logger.info("保存新聊天流程配置")
        try:
            # 使用get方法简化字段赋值，设置合理默认值
            chat_flow_config = ChatFlowConfig(
                id=ObjectId(),
                name=config_data.get('name', 'Unnamed Workflow'),
                description=config_data.get('description', ''),
                nodes=config_data.get('nodes', []),
                edges=config_data.get('edges', []),
                position=config_data.get('position', []),
                zoom=config_data.get('zoom', 1.0),
                viewport=config_data.get('viewport', {}),
                version=config_data.get('version'),
                version_no=config_data.get('version_no', 0),
                created_by=config_data.get('created_by'),
                created_time=datetime.datetime.utcnow(),
                updated_time=datetime.datetime.utcnow()
            )

            chat_flow_config.save(force_insert=True)
            logger.info(f"聊天流程配置保存成功! ID: {chat_flow_config.id}")
            return chat_flow_config
        except Exception as e:
            logger.error(f"保存聊天流程配置失败: {str(e)}", exc_info=True)
            raise

    def update_chat_flow_config(self, update_data: Dict[str, Any]) -> Optional[ChatFlowConfig]:
        """更新聊天流程配置（通过ID定位）"""
        config_id = update_data.get('id')
        logger.info(f"更新聊天流程配置: {config_id}")

        # 验证必要参数
        if not config_id:
            logger.warning("更新失败: 缺少id参数")
            raise ValueError("更新数据必须包含id")

        try:
            # 按ID查询单条记录
            chat_flow_config = ChatFlowConfig.objects(Q(id=ObjectId(config_id))).first()
            if not chat_flow_config:
                logger.warning(f"未找到ID为{config_id}的聊天流程配置")
                return None

            # 定义可更新的字段映射
            update_fields = {
                'name': lambda v: v,
                'description': lambda v: v,
                'nodes': lambda v: v,
                'edges': lambda v: v,
                'position': lambda v: v,
                'zoom': lambda v: v,
                'viewport': lambda v: v,
                'version': lambda v: v,
                'version_no': lambda v: v,
                'updated_by': lambda v: v,
                'updated_time': lambda _: datetime.datetime.utcnow()  # 自动更新时间
            }

            # 批量更新字段
            for field, processor in update_fields.items():
                if field in update_data:
                    setattr(chat_flow_config, field, processor(update_data[field]))

            chat_flow_config.save()
            logger.info(f"聊天流程配置更新成功: {config_id}")
            return chat_flow_config
        except Exception as e:
            logger.error(f"更新聊天流程配置失败: {str(e)}", exc_info=True)
            raise

    def delete_chat_flow_config(self, delete_params: Dict[str, Any]) -> int:
        """删除聊天流程配置（通过ID）"""
        logger.info("删除聊天流程配置")

        # 验证必要参数
        config_id = delete_params.get('id')
        if not config_id:
            logger.warning("删除失败: 缺少id参数")
            raise ValueError("删除数据必须包含id")

        try:
            # 按ID查询并删除（返回删除数量）
            query = Q(id=ObjectId(config_id))
            deleted_count = ChatFlowConfig.objects(query).delete()

            if deleted_count == 0:
                logger.warning(f"未找到ID为{config_id}的聊天流程配置，删除失败")
            else:
                logger.info(f"聊天流程配置删除成功: {config_id}，共删除{deleted_count}条记录")

            return deleted_count
        except Exception as e:
            logger.error(f"删除聊天流程配置失败: {str(e)}", exc_info=True)
            raise
