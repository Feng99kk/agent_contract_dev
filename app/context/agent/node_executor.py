from abc import ABC, abstractmethod


class NodeExecutor(ABC):
    """节点执行器抽象基类"""

    def __init__(self, context, **kwargs):
        self.context = context

    @abstractmethod
    async def execute(self, node):
        """执行节点逻辑"""
        pass