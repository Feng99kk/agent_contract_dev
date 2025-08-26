from app.context.agent.strategy.ai_agent_strategy import AIAgentStrategy
import logging

logger = logging.getLogger(__name__)

class DefaultAgentStrategy(AIAgentStrategy):
    """默认API调用策略"""

    def execute(self, api_data):
        logger.warning(f"⚠️ 使用默认API策略: {api_data}")
        return {
            "status": "default",
            "message": "未配置特定API策略",
            "api_name": api_data
        }