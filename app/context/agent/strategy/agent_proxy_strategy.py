from datetime import datetime
from app.context.agent.strategy.ai_agent_strategy import ApiStrategy, AIAgentManager
from app.context.agent.strategy.data_analysis_strategy import DataAnalysisStrategy
from app.context.agent.strategy.default_agent_strategy import DefaultAgentStrategy
from app.context.agent.strategy.merge_report_strategy import MergeReportStrategy
from app.context.agent.strategy.question_format_strategy import QuestionFormatStrategy
from app.context.agent.strategy.report_generator_strategy import ReportGeneratorStrategy
from app.context.agent.strategy.text2_sql_strategy import Text2SqlStrategy
import logging
logger = logging.getLogger(__name__)

class AgentProxyStrategy(ApiStrategy):
    """代理API调用策略"""

    def __init__(self, params):
        self.params = params

    def execute(self, api_data):
        agent_title = api_data['title']
        agent_strategy = api_data.get('strategy', 'text2sql')  # 使用传递的策略类型
        # 从api_data中提取prompt_setting（来自节点配置）
        prompt_setting = api_data.get('prompt_setting', '')
        # 从api_data中提取prompt_setting（来自节点配置）
        analysis_config = api_data.get('analysis_config', {})
        # 取db配置信息
        db_config = api_data.get('db_config', {})
        # 获取chat_config
        chat_config = api_data.get('chat_config', {})
        echarts_type = api_data.get('echarts_type', '')
        layout_type = api_data.get('layout_type', '')
        show_think = api_data.get('show_think',False)
        task_id = api_data['context'].get('task_id', '')

        logger.info(f"获取到task_id: {task_id} (来自上下文)")
        logger.info(
            f"🔧 调用代理API: {agent_title}, 策略: {agent_strategy},prompt：{prompt_setting},db_config:{db_config}")

        # 合并前置节点的输出到参数中
        # 合并参数：包含原始参数、前置节点数据、prompt_setting
        merged_params = {
            **self.params,
            'predecessors_data': api_data.get('predecessors_data', {}),
            'prompt_setting': prompt_setting,
            'db_config': db_config,
            'analysis_config': analysis_config,
            'echarts_type': echarts_type,
            'layout_type': layout_type,
            'chat_config': chat_config,
            'show_think': show_think,
            'task_id': task_id
        }

        strategy = self.get_strategy(agent_strategy)  # 根据策略类型获取策略实现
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
            "default": DefaultAgentStrategy(),
            # "agent_proxy": Text2SqlStrategy(),
            "question_split": QuestionFormatStrategy(),
            "text2sql": Text2SqlStrategy(),
            "data_analysis": DataAnalysisStrategy(),
            "report_generator": ReportGeneratorStrategy(),
            "merge_report": MergeReportStrategy()
        }
        return strategies.get(strategy_type, DefaultAgentStrategy())
