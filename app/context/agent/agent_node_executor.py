import asyncio

from app.context.agent.node_executor import NodeExecutor
from app.context.agent.strategy.default_agent_strategy import DefaultAgentStrategy
from concurrent.futures import ThreadPoolExecutor
import logging

logger = logging.getLogger(__name__)

class AgentNodeExecutor(NodeExecutor):
    """代理节点执行器"""

    def __init__(self, context, api_strategy=None, predecessor_ids=None, **kwargs):
        super().__init__(context)
        self.api_strategy = api_strategy or DefaultAgentStrategy()
        self.predecessor_ids = predecessor_ids or []

    async def execute(self, node):
        node_id = node['id']
        title = node['data'].get('title', '未命名代理')
        strategy = node['data'].get('strategy', 'text2sql')  # 获取节点配置的策略
        prompt_setting = node['data'].get('prompt', '')  # 获取节点配置的prompt
        db_config = node['data'].get('db_config', {})  # 获取节点配置的db_config
        chat_config = node['data'].get('chat_config', {})  # 获取chatbox配置
        analysis_config = node['data'].get('analysis_config', {})  # 获取analysis_config配置
        echarts_type = node['data'].get('echarts_type', '')  # echarts图表类型，柱状图，折线图，饼图
        layout_type = node['data'].get('layout_type', '')
        show_think = node['data'].get('show_think', False)
        logger.info(
            f"🤖 执行代理节点: {title} (ID: {node_id}), 策略: {strategy},提示词:{prompt_setting},数据库配置:{db_config}")

        # 收集前置节点的输出
        predecessors_data = {}
        for pred_id in self.predecessor_ids:
            output = self.context.get_predecessor_output(pred_id)
            if output is not None:
                predecessors_data[pred_id] = output
                logger.info(f"获取到前置节点 {pred_id} 的输出: {output}")

        # 准备API调用数据（包含前置节点输出）
        api_data = {
            'node_id': node_id,
            'title': title,
            'strategy': strategy,  # 传递策略类型
            'prompt_setting': prompt_setting,
            'db_config': db_config,
            'chat_config': chat_config,
            'analysis_config': analysis_config,
            'echarts_type': echarts_type,
            'layout_type': layout_type,
            'show_think': show_think,
            'context': self.context.data,
            'position': node.get('position', {}),
            'predecessors_data': predecessors_data
        }

        # 异步执行策略
        loop = asyncio.get_running_loop()
        with ThreadPoolExecutor() as pool:
            result = await loop.run_in_executor(
                pool,
                self.api_strategy.execute,
                api_data
            )

        # 保存结果到上下文
        self.context.add_data(f'params_setting', prompt_setting)
        self.context.add_data(f'node_{node_id}', result)
        self.context.add_data(f'node_{node_id}_think', result)
        self.context.set_predecessor_output(node_id, result)  # 存储为后续节点的输入
        self.context.current_step += 1

        return result