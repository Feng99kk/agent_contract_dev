from datetime import datetime

from app.context.chatflow.strategy.base_strategy import BaseStrategy


class NotificationStrategy(BaseStrategy):
    """通知策略模拟"""

    def execute(self, params):
        return {
            "notification_type": "email",
            "recipient": "sales@example.com",
            "subject": "新的客户分析报告",
            "status": "sent",
            "timestamp": datetime.now().isoformat()
        }
