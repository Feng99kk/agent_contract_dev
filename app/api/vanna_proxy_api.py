from pydantic import BaseModel
from app.config import settings
from typing import Optional, Dict, Any, List
import logging

from app.api.vanna.database_strategy_factory import DatabaseStrategyFactory, DatabaseStrategy, CustomVanna

logger = logging.getLogger(__name__)


# 请求模型
class SQLRequest(BaseModel):
    question: Optional[str] = None
    db_config: Optional[dict] = None
    include_explanation: bool = False


class TrainRequest(BaseModel):
    ddl: Optional[str] = None
    documentation: Optional[str] = None
    sql: Optional[str] = None


# 响应模型
class SQLResponse(BaseModel):
    question: str
    sql: str
    explanation: Optional[str] = None
    result: Optional[List[Dict[str, Any]]] = None


class VannaProxyApi:
    """Vanna代理服务类，封装数据库连接测试、SQL生成和执行等功能"""

    @classmethod
    def test_db_connect(cls, request: SQLRequest) -> bool:
        """
        测试数据库连接是否成功
        :param request: 包含数据库配置的请求对象
        :return: 连接成功返回True，否则抛出异常
        """
        try:
            if not request.db_config:
                raise ValueError("数据库配置不能为空")

            database_strategy = DatabaseStrategyFactory.create_strategy(request.db_config)
            database_strategy.get_connection()
            logger.info("数据库连接测试成功")
            return True
        except Exception as e:
            logger.error(f"数据库连接测试失败: {str(e)}", exc_info=True)
            raise

    @classmethod
    def generate_sql(cls, request: SQLRequest) -> str:
        """
        根据问题生成SQL语句
        :param request: 包含问题和数据库配置的请求对象
        :return: 生成的SQL语句
        """
        try:
            if not request.question:
                raise ValueError("问题参数不能为空")

            if not request.db_config:
                raise ValueError("数据库配置不能为空")

            vanna_instance = cls._get_vanna_instance(request.db_config)
            if not vanna_instance:
                raise RuntimeError("Vanna实例初始化失败")

            # 生成SQL
            generated_sql = vanna_instance.generate_sql(question=request.question)
            logger.info(f"生成的原始SQL: {generated_sql}")

            # 提取纯SQL语句
            sql = vanna_instance.extract_sql_from_text(generated_sql)
            logger.info(f"提取后的SQL:\r\n{sql}")

            return sql
        except Exception as e:
            logger.error(f"生成SQL失败: {str(e)}", exc_info=True)
            raise

    @classmethod
    def execute_sql(cls, request: SQLRequest) -> List[Dict[str, Any]]:
        """
        根据问题生成并执行SQL语句
        :param request: 包含问题和数据库配置的请求对象
        :return: SQL执行结果
        """
        try:
            if not request.question:
                raise ValueError("问题参数不能为空")

            if not request.db_config:
                raise ValueError("数据库配置不能为空")

            vanna_instance = cls._get_vanna_instance(request.db_config)
            if not vanna_instance:
                raise RuntimeError("Vanna实例初始化失败")

            logger.info(f"使用Vanna实例: {vanna_instance}")

            # 生成SQL
            generated_sql = vanna_instance.generate_sql(question=request.question)
            logger.info(f"生成的原始SQL: {generated_sql}")

            # 提取纯SQL语句
            sql = vanna_instance.extract_sql_from_text(generated_sql)
            logger.info(f"执行的SQL:\r\n{sql}")

            # 执行SQL并返回结果
            result = vanna_instance.run_sql(sql=sql)
            logger.info(f"SQL执行结果: {result}")

            return result
        except Exception as e:
            logger.error(f"执行SQL失败: {str(e)}", exc_info=True)
            raise

    @classmethod
    def _get_vanna_instance(cls, db_config: dict) -> Optional[CustomVanna]:
        """
        获取Vanna实例
        :param db_config: 数据库配置
        :return: 初始化好的Vanna实例
        """
        try:
            database_strategy = DatabaseStrategyFactory.create_strategy(db_config)
            return cls._init_vanna(database_strategy, db_config)
        except Exception as e:
            logger.error(f"获取Vanna实例失败: {str(e)}", exc_info=True)
            return None

    @classmethod
    def _init_vanna(cls, database_strategy: DatabaseStrategy, db_config: dict) -> CustomVanna:
        """
        初始化Vanna实例
        :param database_strategy: 数据库策略对象
        :param db_config: 数据库配置
        :return: 初始化好的CustomVanna实例
        """
        try:
            vanna = CustomVanna(
                llm_model=settings.LLM_MODEL,
                embedding_model=settings.EMBEDDING_MODEL,
                ollama_base_url=settings.OLLAMA_BASE_URL,
                db_config=db_config,
                database_strategy=database_strategy
            )
            logger.info("Vanna实例创建成功")
            return vanna
        except Exception as e:
            logger.error(f"初始化Vanna失败: {str(e)}", exc_info=True)
            raise
