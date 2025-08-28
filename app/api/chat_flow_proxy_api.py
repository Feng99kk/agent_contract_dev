import asyncio
import logging
from typing import Dict, Any, List

from app.context.chat_flow_context import WorkflowEngine
from app.services.chat_flow_config_service import ChatFlowConfigService

logger = logging.getLogger(__name__)


class ChatFlowProxyApi:
    """聊天工作流API服务类，封装工作流调用相关功能"""

    def __init__(self):
        self.chat_flow_service = ChatFlowConfigService()

    def call_chat_flow_api(self, data: Dict[str, Any],task_id=None) -> Dict[str, Any]:
        """
        调用聊天工作流API，执行指定工作流并返回结果
        :param data: 包含工作流参数的字典
        :return: 工作流执行结果
        """
        try:
            logger.info(f"接收请求数据: {data}")

            # 提取参数
            workflow_name = data.get("workflow_name", "")
            result = {}

            if not workflow_name:
                result['error'] = "缺少工作流名称参数"
                logger.warning(result)
                return result

            # 查询工作流配置
            param = {"name": workflow_name}
            queryset = self.chat_flow_service.find_chat_flow_config_by_param(param)

            if not queryset:
                result['error'] = f"未找到名称为 '{workflow_name}' 的工作流配置"
                return result

            # 转换为字典格式
            chat_flow_config = queryset.first().to_dict()
            logger.info(f"开始执行工作流: {chat_flow_config}")

            # 构建问题
            prompt = data.get('prompt', '')
            chart_type = data.get('chart_type', '')
            question = f"{prompt} {chart_type}" if chart_type else prompt
            logger.info(f"构建的问题: {question}")

            # 创建并执行工作流
            engine = WorkflowEngine(
                chat_flow_config,
                {"query": question},
                initial_data=data
            )

            # 执行工作流
            execution_results = asyncio.run(engine.execute_workflow(task_id))

            logger.info(f"✅ 工作流执行完结果: {execution_results}")

            # 记录执行摘要
            logger.info("工作流执行摘要:")
            for node_result in execution_results:
                status = node_result['result'].get('status', 'unknown')
                logger.info(f"节点 {node_result['node_id']} ({node_result['node_type']}): {status}")

            # 处理最后一个节点结果
            agent_result = self._process_last_node(execution_results)
            logger.info(f"得到工作流最后结果内容：{agent_result}")

            return agent_result

        except Exception as e:
            logger.error(f"执行工作流失败: {str(e)}", exc_info=True)
            return {'error': str(e)}

    def _process_last_node(self, nodes: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        处理节点列表，提取最后一个元素，并根据其strategy返回对应数据

        参数:
            nodes: 节点列表，每个元素为包含'node_id'、'node_type'、'result'的字典

        返回:
            字典，根据strategy不同包含对应数据
        """
        # 容错处理：确保输入是列表且至少有1个元素
        if not isinstance(nodes, list) or len(nodes) < 1:
            logger.warning("节点列表为空或格式不正确")
            return {}

        # 获取最后一个元素
        last_node = nodes[-1]
        logger.info(f"最后一个节点: {last_node}")

        # 提取该节点的result（默认空字典避免KeyError）
        node_result = last_node['result'].get('final_result', {})
        logger.info(f"最后节点的结果: {node_result}")

        return node_result
