import pandas as pd
import psycopg2
from psycopg2.extras import RealDictCursor
from sqlalchemy import create_engine
from app.config import settings
from app.api.vanna.database_strategy import DatabaseStrategy
import logging
logger = logging.getLogger(__name__)
class PostgresStrategy(DatabaseStrategy):
    """PostgreSQL数据库策略实现"""

    def __init__(self, db_config: dict):
        self.db_config = db_config
        self.db_type = "postgres"
        logger.info(f"get db_config: {self.db_config}")
        logger.info(
            f"初始化PostgreSQL连接: {db_config['db_user']}@{db_config['db_host']}:"
            f"{db_config['db_port']}/{db_config['db_name']}"
        )

    def get_connection(self):
        try:
            logger.info(f"testing postgres database connection")
            return psycopg2.connect(
                dbname=self.db_config['db_name'],
                host=self.db_config['db_host'],
                port=self.db_config['db_port'],
                user=self.db_config['db_user'],
                password=self.db_config['db_password'],
                connect_timeout=10
            )
        except Exception as e:
            logger.error(f"PostgreSQL连接失败: {str(e)}")
            raise e

    def run_sql(self, sql: str) -> pd.DataFrame:
        try:
            with self.get_connection() as conn:
                with conn.cursor(cursor_factory=RealDictCursor) as cur:
                    cur.execute(sql)
                    if cur.description:  # 有查询结果
                        result = cur.fetchall()
                        return pd.DataFrame(result)
                    else:  # 无查询结果（如INSERT/UPDATE）
                        conn.commit()
                        return pd.DataFrame()
        except Exception as e:
            logger.error(f"PostgreSQL SQL执行错误: {sql} - {str(e)}")
            raise Exception(f"SQL执行错误: {str(e)}")

    def create_engine(self):
        config = {
            "user": self.db_config.get("db_user") or settings.DB_USER,
            "password": self.db_config.get("db_password") or settings.DB_PASSWORD,
            "host": self.db_config.get("db_host") or settings.DB_HOST,
            "database": self.db_config.get("db_name") or settings.DB_NAME,
            "port": self.db_config.get("db_port") or settings.DB_PORT
        }
        try:
            conn_str = f"postgresql+psycopg2://{config['user']}:{config['password']}@{config['host']}:" \
                       f"{config['port']}/{config['database']}"
            engine = create_engine(conn_str)
            # 测试连接
            with engine.connect():
                logger.info("PostgreSQL引擎连接成功")
            return engine
        except Exception as e:
            logger.error(f"PostgreSQL引擎创建失败: {str(e)}")
            raise RuntimeError(f"无法创建PostgreSQL引擎: {str(e)}")