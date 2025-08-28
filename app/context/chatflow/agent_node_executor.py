import asyncio
from concurrent.futures import ThreadPoolExecutor

from app.context.chatflow.strategy.default_api_strategy import DefaultApiStrategy
from app.context.chatflow.node_executor import NodeExecutor
import logging

logger = logging.getLogger(__name__)

class AgentNodeExecutor(NodeExecutor):
    """代理节点执行器"""

    def __init__(self, context, api_strategy=None, predecessor_ids=None, **kwargs):
        super().__init__(context)
        self.api_strategy = api_strategy or DefaultApiStrategy()
        self.predecessor_ids = predecessor_ids or []

    async def execute(self, node):
        node_id = node['id']
        title = node['data'].get('title', '未命名代理')
        strategy = node['data'].get('strategy', 'data_analysis')
        prompt_setting = node['data'].get('prompt', '')
        analysis_config = node['data'].get('analysis_config', {})

        logger.info(f"🤖 执行代理节点: {title} (ID: {node_id}), 策略: {strategy}")

        # 收集前置节点的输出
        predecessors_data = {}
        for pred_id in self.predecessor_ids:
            output = self.context.get_predecessor_output(pred_id)
            if output is not None:
                predecessors_data[pred_id] = output

        # 准备API调用数据
        api_data = {
            'node_id': node_id,
            'title': title,
            'strategy': strategy,
            'prompt_setting': prompt_setting,
            'analysis_config': analysis_config,
            'context': self.context.data,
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

        # logger.info(f"context:{self.context},result:{result}")
        # 保存结果到上下文
        self.context.add_data(f'node_{node_id}', result)
        # 新增：将代理节点的result结果存入上下文，供后续代码节点使用
        self.context.add_data('result', result['result'])
        self.context.set_predecessor_output(node_id, result)
        self.context.current_step += 1

        return result