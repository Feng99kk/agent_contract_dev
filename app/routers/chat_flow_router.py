from fastapi import Depends, status
from typing import Dict, Any, List, Optional
from bson.objectid import ObjectId
import logging
import datetime

from .base_router import BaseRouter
from ..dependencies import get_db
from ..services.chat_flow_config_service import ChatFlowConfigService
from ..schemas.chat_flow_config import ChatFlowConfigCreate, ChatFlowConfigUpdate
from ..schemas.common import ApiResponse
from ..utils.db_utils import paginate_query
from ..exceptions import (
    NotFoundException,
    DatabaseException,
    ValidationException
)

# 导入工作流引擎相关类
from ..context.chat_flow_context import WorkflowEngine

logger = logging.getLogger(__name__)
chat_flow_service = ChatFlowConfigService()


class ChatFlowRouter(BaseRouter):
    def __init__(self):
        logger.info("Initializing ChatFlowRouter")
        super().__init__()
        self.router = self._register_routes()

    def _register_routes(self):
        """注册所有路由处理方法并添加Swagger文档注解"""
        # 执行聊天工作流
        self.router.post(
            "/runChatFlow",
            response_model=ApiResponse,
            summary="执行聊天工作流",
            description="根据工作流名称执行对应的聊天工作流，返回执行结果",
            tags=["聊天工作流"]
        )(self.run_chat_flow)

        # 分页查询配置列表
        self.router.post(
            "/queryChatFlowConfigList",
            response_model=ApiResponse,
            summary="分页查询聊天流程配置",
            description="分页查询聊天工作流配置列表，支持条件筛选",
            tags=["聊天工作流配置"]
        )(self.query_chat_flow_config_list)

        # 按参数查询配置
        self.router.post(
            "/findChatFlowConfigByParam",
            response_model=ApiResponse,
            summary="按参数查询聊天流程配置",
            description="根据指定参数查询匹配的聊天工作流配置",
            tags=["聊天工作流配置"]
        )(self.find_chat_flow_config_by_param)

        # 保存配置
        self.router.post(
            "/saveChatFlowConfig",
            response_model=ApiResponse,
            status_code=status.HTTP_201_CREATED,
            summary="创建聊天流程配置",
            description="新增聊天工作流配置并保存到数据库",
            tags=["聊天工作流配置"]
        )(self.save_chat_flow_config)

        # 更新配置
        self.router.post(
            "/updateChatFlowConfig",
            response_model=ApiResponse,
            summary="更新聊天流程配置",
            description="根据ID更新已有的聊天工作流配置",
            tags=["聊天工作流配置"]
        )(self.update_chat_flow_config)

        # 删除配置
        self.router.post(
            "/deleteChatFlowConfig",
            response_model=ApiResponse,
            summary="删除聊天流程配置",
            description="根据ID删除指定的聊天工作流配置",
            tags=["聊天工作流配置"]
        )(self.delete_chat_flow_config)

        return self.router

    def build_param(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """构建查询参数的辅助函数"""
        params = {}
        if data.get('name'):
            params['name'] = data.get('name')
        if data.get('id'):
            params['id'] = ObjectId(data.get('id'))
        return params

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
                    result[k] = v.isoformat()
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

    async def run_chat_flow(
            self,
            data: Dict[str, Any]
    ):
        """执行聊天工作流"""
        try:
            logger.info(f"接收请求数据: {data}")

            # 提取参数
            workflow_name = data.get("workflow_name", "")

            if not workflow_name:
                raise ValidationException("缺少工作流名称参数")

            # 查询工作流配置
            param = {"name": workflow_name}
            queryset = chat_flow_service.find_chat_flow_config_by_param(param)

            if not queryset:
                raise NotFoundException(f"未找到名称为 '{workflow_name}' 的工作流配置")

            # 转换为字典格式
            chat_flow_config = queryset.first().to_dict()
            logger.info(f"开始执行工作流: {chat_flow_config}")

            prompt = data.get('prompt')
            question = f"{prompt} {data.get('chart_type')}" if data.get('chart_type') else prompt
            logger.info(f"question: {question}")

            # 创建并执行工作流
            engine = WorkflowEngine(chat_flow_config, {"query": question}, initial_data=data)

            # 执行工作流（使用异步方式）
            execution_results = await engine.execute_workflow()

            logger.info(f"✅ 工作流执行完结果: {execution_results}")

            # 记录执行摘要
            logger.info("工作流执行摘要:")
            for result in execution_results:
                status = result['result'].get('status', 'unknown')
                logger.info(f"节点 {result['node_id']} ({result['node_type']}): {status}")

            # 处理最后一个节点结果
            agent_result = self._process_last_node(execution_results)
            agent_results = [agent_result]

            logger.info(f"得到工作流最后结果内容：{agent_results}")

            return ApiResponse(
                status=200,
                message="success",
                data=agent_results
            )

        except (ValidationException, NotFoundException) as e:
            raise
        except Exception as e:
            logger.error(f"执行工作流失败: {str(e)}", exc_info=True)
            raise DatabaseException(f"执行工作流时发生错误: {str(e)}") from e

    async def query_chat_flow_config_list(
            self,
            data: Dict[str, Any],
            db=Depends(get_db)
    ):
        """分页查询聊天流程配置列表"""
        try:
            if logger.isEnabledFor(logging.DEBUG):
                logger.info("call query_chat_flow_config_list")

            # 处理分页参数
            ui_page = data.get('page', {})
            params = self.build_param(data)

            # 获取分页数据
            queryset, ui_page = paginate_query('chat_flow_config', ui_page, params)

            # 将对象列表转换为字典列表
            dict_list = [self._to_dict(obj) for obj in queryset]
            logger.info(f"查询到的工作流配置: {dict_list}")

            return ApiResponse(
                status=200,
                message="success",
                data=dict_list,
                page=ui_page
            )
        except Exception as e:
            logger.error(f"查询工作流配置列表失败: {str(e)}", exc_info=True)
            raise DatabaseException(f"查询工作流配置列表失败: {str(e)}") from e

    async def find_chat_flow_config_by_param(
            self,
            data: Dict[str, Any]
    ):
        """根据参数查询聊天流程配置"""
        try:
            logger.info("call find_chat_flow_config_by_param")
            queryset = chat_flow_service.find_chat_flow_config_by_param(data)

            # 将对象列表转换为字典列表
            dict_list = [obj.to_dict() for obj in queryset]
            logger.info(f"查询结果: {dict_list}")

            return ApiResponse(
                status=200,
                message="success",
                data=dict_list  # data字段填充工作流详情
            )
        except Exception as e:
            logger.error(f"查询工作流配置失败: {str(e)}", exc_info=True)
            raise DatabaseException(f"查询工作流配置失败: {str(e)}") from e

    async def save_chat_flow_config(
            self,
            config: ChatFlowConfigCreate
    ):
        """保存聊天流程配置"""
        try:
            if logger.isEnabledFor(logging.DEBUG):
                logger.info("call save_chat_flow_config")

            config_data = config.dict()
            chat_flow_config = chat_flow_service.save_chat_flow_config(config_data)
            logger.info(f"插入数据: {chat_flow_config}")

            return ApiResponse(
                status=200,
                message="success",
                data=chat_flow_config.to_dict()
            )
        except Exception as e:
            logger.error(f"保存工作流配置失败: {str(e)}", exc_info=True)
            raise DatabaseException(f"保存工作流配置失败: {str(e)}") from e

    async def update_chat_flow_config(
            self,
            config: ChatFlowConfigUpdate
    ):
        """更新聊天流程配置"""
        try:
            update_data = config.dict()
            config_id = update_data.get('id')

            if not config_id:
                raise ValidationException("工作流ID缺失")

            chat_flow_service.update_chat_flow_config(update_data)
            return ApiResponse(
                status=200,
                message="success"
            )
        except ValidationException as e:
            raise
        except Exception as e:
            logger.error(f"更新工作流配置失败: {str(e)}", exc_info=True)
            raise DatabaseException(f"更新工作流配置失败: {str(e)}") from e

    async def delete_chat_flow_config(
            self,
            data: Dict[str, Any]
    ):
        """删除聊天流程配置"""
        try:
            config_id = data.get('id')
            if not config_id:
                raise ValidationException("工作流ID缺失")

            chat_flow_service.delete_chat_flow_config(data)
            return ApiResponse(
                status=200,
                message="success"
            )
        except ValidationException as e:
            raise
        except Exception as e:
            logger.error(f"删除工作流配置失败: {str(e)}", exc_info=True)
            raise DatabaseException(f"删除工作流配置失败: {str(e)}") from e

    def _process_last_node(self, nodes: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        处理节点列表，提取最后一个元素，并根据其strategy返回对应数据
        """
        # 容错处理：确保输入是列表且至少有1个元素
        if not isinstance(nodes, list) or len(nodes) < 1:
            return {}

        # 获取最后一个元素
        last_node = nodes[-1]
        logger.info(f"last_node: {last_node}")

        # 提取该节点的result（默认空字典避免KeyError）
        node_result = last_node['result'].get('final_result', {})
        logger.info(f"node_result: {node_result}")
        return node_result

    def _generate_execution_result(self, nodes_data: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        处理节点执行数据，生成结构化的execution_results
        """
        # 用于存储所有节点的结构化执行结果
        execution_results = []

        for node in nodes_data:
            # 提取节点基础信息
            node_id = node.get('node_id')
            node_type = node.get('node_type')
            node_result = node.get('result', {})  # 节点的执行结果详情

            # 结构化当前节点的执行信息
            structured_node = {
                "node_id": node_id,
                "node_type": node_type,
                "status": node_result.get('status'),  # 执行状态（success/completed等）
                "details": node_result  # 保留完整的结果详情
            }

            execution_results.append(structured_node)

        return execution_results
