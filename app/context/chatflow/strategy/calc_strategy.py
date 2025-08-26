from datetime import datetime
from app.context.chatflow.strategy.base_strategy import BaseStrategy


class CalcStrategy(BaseStrategy):
    """通知策略模拟"""

    def execute(self, params):
        return {
            "calc_type": "number",
            "content": "calc................",
            "subject": "新的客户分析报告",
            "status": "sent",
            "timestamp": datetime.now().isoformat()
        }