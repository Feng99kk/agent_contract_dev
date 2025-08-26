from typing import Dict, List, Optional, Any
from bson.objectid import ObjectId
import datetime
import logging
from mongoengine import Q
from app.models import LLMProvider

logger = logging.getLogger(__name__)


class LLMProviderService:
    """LLM提供者服务类，封装LLM提供者相关的数据库操作"""

    def __init__(self):
        # 初始化服务
        pass

    def _build_query(self, params: Dict[str, Any]) -> Q:
        """构建查询条件的私有辅助函数"""
        query = Q()
        if params.get('id'):
            query &= Q(id=ObjectId(params['id']))
        if params.get('model_name'):
            query &= Q(model_name=params['model_name'])
        if params.get('model_type'):
            query &= Q(model_type=params['model_type'])
        if params.get('provider_type'):
            query &= Q(provider_type=params['provider_type'])
        if params.get('is_default') is not None:
            query &= Q(is_default=params['is_default'])
        return query

    def find_llm_provider_by_param(self, params: Dict[str, Any]) -> List[LLMProvider]:
        """根据参数查询LLM提供者列表"""
        logger.info("查询LLM提供者: find_llm_provider_by_param")
        try:
            query = self._build_query(params)
            logger.info(f"查询条件: {query}")
            return LLMProvider.objects(query)
        except Exception as e:
            logger.error(f"查询LLM提供者失败: {str(e)}", exc_info=True)
            raise

    def save_llm_provider(self, model_param: Dict[str, Any]) -> LLMProvider:
        """保存新的LLM提供者配置"""
        logger.info("保存新LLM提供者配置")
        try:
            # 使用get方法简化字段赋值，设置合理默认值
            llm_provider = LLMProvider(
                id=ObjectId(),
                model_name=model_param.get('model_name', ''),
                model_type=model_param.get('model_type', ''),
                provider_type=model_param.get('provider_type', ''),
                api_key=model_param.get('api_key', ''),
                base_url=model_param.get('base_url', ''),
                token_number=model_param.get('token_number', 40000000),
                is_default=model_param.get('is_default', False),
                created_by=model_param.get('created_by'),
                updated_by=model_param.get('updated_by'),
                created_time=datetime.datetime.utcnow(),  # 使用UTC时间更规范
                updated_time=datetime.datetime.utcnow()
            )

            llm_provider.save(force_insert=True)
            logger.info(f"LLM提供者保存成功! ID: {llm_provider.id}")
            return llm_provider
        except Exception as e:
            logger.error(f"保存LLM提供者失败: {str(e)}", exc_info=True)
            raise

    def update_llm_provider(self, update_data: Dict[str, Any]) -> Optional[LLMProvider]:
        """更新LLM提供者配置（通过ID定位）"""
        logger.info(f"更新LLM提供者配置: {update_data.get('id')}")

        # 验证必要参数
        provider_id = update_data.get('id')
        if not provider_id:
            logger.warning("更新失败: 缺少id参数")
            raise ValueError("更新数据必须包含id")

        try:
            # 按ID查询单条记录
            llm_provider = LLMProvider.objects(Q(id=ObjectId(provider_id))).first()
            if not llm_provider:
                logger.warning(f"未找到ID为{provider_id}的LLM提供者配置")
                return None

            # 定义可更新的字段映射
            update_fields = {
                'model_name': lambda v: v,
                'model_type': lambda v: v,
                'provider_type': lambda v: v,
                'api_key': lambda v: v,
                'base_url': lambda v: v,
                'token_number': lambda v: v,
                'is_default': lambda v: v,
                '__v': lambda v: v,
                'updated_by': lambda v: v,
                'updated_time': lambda _: datetime.datetime.utcnow()  # 自动更新时间
            }

            # 批量更新字段
            for field, processor in update_fields.items():
                if field in update_data:
                    setattr(llm_provider, field, processor(update_data[field]))

            llm_provider.save()
            logger.info(f"LLM提供者配置更新成功: {provider_id}")
            return llm_provider
        except Exception as e:
            logger.error(f"更新LLM提供者配置失败: {str(e)}", exc_info=True)
            raise

    def delete_llm_provider(self, delete_params: Dict[str, Any]) -> int:
        """删除LLM提供者配置（通过ID）"""
        logger.info("删除LLM提供者配置")

        # 验证必要参数
        provider_id = delete_params.get('id')
        if not providerid:
            logger.warning("删除失败: 缺少id参数")
            raise ValueError("删除数据必须包含id")

        try:
            # 按ID查询并删除（返回删除数量）
            query = Q(id=ObjectId(provider_id))
            deleted_count = LLMProvider.objects(query).delete()

            if deleted_count == 0:
                logger.warning(f"未找到ID为{provider_id}的LLM提供者配置，删除失败")
            else:
                logger.info(f"LLM提供者配置删除成功: {provider_id}，共删除{deleted_count}条记录")

            return deleted_count
        except Exception as e:
            logger.error(f"删除LLM提供者配置失败: {str(e)}", exc_info=True)
            raise
