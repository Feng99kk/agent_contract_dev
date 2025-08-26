import pandas as pd
from abc import ABC, abstractmethod  # 抽象基类


class DatabaseStrategy(ABC):
    """数据库操作策略抽象基类"""

    @abstractmethod
    def __init__(self, db_config: dict):
        """初始化数据库配置"""
        pass

    @abstractmethod
    def get_connection(self):
        """获取数据库连接"""
        pass

    @abstractmethod
    def run_sql(self, sql: str) -> pd.DataFrame:
        """执行SQL并返回DataFrame"""
        pass

    @abstractmethod
    def create_engine(self):
        """创建SQLAlchemy引擎"""
        pass
