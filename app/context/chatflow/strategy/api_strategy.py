from abc import ABC, abstractmethod



# ------------------------------
# 模拟策略类
# ------------------------------
class AIAgentManager:
    """AI代理管理器模拟类"""

    def __init__(self, strategy):
        self.strategy = strategy

    def run_agent(self, params):
        """运行代理并返回结果"""
        return self.strategy.execute(params)


class ApiStrategy(ABC):
    """API调用策略接口"""

    @abstractmethod
    def execute(self, api_data):
        pass