from abc import ABC, abstractmethod

class BaseStrategy(ABC):
    """策略基类"""

    @abstractmethod
    def execute(self, params):
        pass
