from app.api.vanna.database_strategy import DatabaseStrategy
import pymysql  # MySQL驱动
from pymysql.cursors import DictCursor  # MySQL字典游标
from sqlalchemy import create_engine
from app.config import settings
import pandas as pd
import logging


logger = logging.getLogger(__name__)
#### MySQL策略实现
class MySQLStrategy(DatabaseStrategy):
    """MySQL数据库策略实现"""

    def __init__(self, db_config: dict):
        self.db_config = db_config
        self.db_type = "mysql"
        # 设置默认端口（MySQL默认3306）
        if "db_port" not in self.db_config:
            self.db_config["db_port"] = 3306
        logger.info(
            f"初始化MySQL连接: {db_config['db_user']}@{db_config['db_host']}:"
            f"{db_config['db_port']}/{db_config['db_name']}"
        )

    def get_connection(self):
        try:
            logger.info(f"testing mysql database connection")
            return pymysql.connect(
                db=self.db_config['db_name'],
                host=self.db_config['db_host'],
                port=int(self.db_config['db_port']),
                user=self.db_config['db_user'],
                password=self.db_config['db_password'],
                charset='utf8mb4',
                connect_timeout=10,
                cursorclass=DictCursor  # 默认使用字典游标
            )
        except Exception as e:
            logger.error(f"MySQL连接失败: {str(e)}")
            raise e

    def run_sql(self, sql: str) -> pd.DataFrame:
        try:
            # new_sql = sql.replace('%', '%%')
            # logger.info(f"转换sql:{new_sql}")
            with self.get_connection() as conn:
                with conn.cursor() as cur:
                    cur.execute(sql)
                    if cur.description:  # 有查询结果
                        result = cur.fetchall()
                        return pd.DataFrame(result)
                    else:  # 无查询结果（如INSERT/UPDATE）
                        conn.commit()
                        return pd.DataFrame()
        except Exception as e:
            logger.error(f"MySQL SQL执行错误: {sql} - {str(e)}")
            raise Exception(f"SQL执行错误: {str(e)}")

    def create_engine(self):
        logger.info(f"database config:{self.db_config}")
        config = {
            "user": self.db_config.get("db_user") or settings.DB_USER,
            "password": self.db_config.get("db_password") or settings.DB_PASSWORD,
            "host": self.db_config.get("db_host") or settings.DB_HOST,
            "database": self.db_config.get("db_name") or settings.DB_NAME,
            "port": int(self.db_config.get("db_port")) or 3306
        }
        try:
            conn_str = f"mysql+pymysql://{config['user']}:{config['password']}@{config['host']}:{config['port']}/{config['database']}?charset=utf8mb4"
            logger.info(f"conn_str: {conn_str}")
            engine = create_engine(conn_str)
            # 测试连接
            with engine.connect():
                logger.info("MySQL引擎连接成功")
            return engine
        except Exception as e:
            logger.error(f"MySQL引擎创建失败: {str(e)}")
            raise RuntimeError(f"无法创建MySQL引擎: {str(e)}")
