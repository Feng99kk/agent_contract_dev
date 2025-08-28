from datetime import datetime

from app.context.chatflow.strategy.api_strategy import ApiStrategy, AIAgentManager
from app.context.chatflow.strategy.calc_strategy import CalcStrategy
from app.context.chatflow.strategy.data_analysis_strategy import DataAnalysisStrategy
from app.context.chatflow.strategy.notification_strategy import NotificationStrategy
from app.context.chatflow.strategy.report_generator_strategy import ReportGeneratorStrategy
import logging

logger = logging.getLogger(__name__)
class AgentProxyStrategy(ApiStrategy):
    """代理API调用策略"""

    def __init__(self, params):
        self.params = params

    def execute(self, api_data):
        agent_title = api_data['title']
        agent_strategy = api_data.get('strategy', 'data_analysis')
        prompt_setting = api_data.get('prompt_setting', '')
        # 从api_data中提取prompt_setting（来自节点配置）
        analysis_config = api_data.get('analysis_config', {})
        task_id = api_data['context'].get('task_id', '')

        logger.info(f"获取到task_id: {task_id}")

        # 取db配置信息

        # 合并参数，包含前置节点数据
        merged_params = {
            **self.params,
            'predecessors_data': api_data.get('predecessors_data', {}),
            'prompt_setting': prompt_setting,
            'analysis_config': analysis_config,
            'task_id': task_id,
            'context_data': api_data.get('context_data', {})
        }

        # 获取策略实现
        strategy = self.get_strategy(agent_strategy)
        agent_manager = AIAgentManager(strategy)
        result = agent_manager.run_agent(merged_params)

        return {
            "status": "success",
            "api_name": agent_title,
            "strategy": agent_strategy,
            "result": result,
            "timestamp": datetime.now().isoformat()
        }

    def get_strategy(self, strategy_type):
        """根据策略类型获取策略实现"""
        strategies = {
            "data_analysis": DataAnalysisStrategy(),
            "report_generator": ReportGeneratorStrategy(),
            "notification": NotificationStrategy(),
            "calc":CalcStrategy()
        }
        return strategies.get(strategy_type, DataAnalysisStrategy())

