from app.context.chatflow.strategy.api_strategy import ApiStrategy
import logging

logger = logging.getLogger(__name__)

class DefaultApiStrategy(ApiStrategy):
    """默认API调用策略"""

    def execute(self, api_data):
        logger.warning(f"⚠️ 使用默认API策略: {api_data.get('title')}")
        return {"status": "default", "api_name": api_data.get('title')}