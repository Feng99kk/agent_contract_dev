import os
import requests
import pandas as pd
import chromadb
from typing import List, Dict, Optional
from app.api.vanna.database_strategy import DatabaseStrategy
from app.api.vanna.postgres_strategy import PostgresStrategy
from app.api.vanna.mysql_strategy import MySQLStrategy
import logging


logger = logging.getLogger(__name__)
#### 策略工厂类（用于创建策略实例）
class DatabaseStrategyFactory:
    """数据库策略工厂，根据配置创建对应策略实例"""
    @staticmethod
    def create_strategy(db_config: dict) -> DatabaseStrategy:
        db_type = db_config.get("db_type", "postgres").lower()
        logger.info(f"db_type: {db_type}")
        if db_type == "postgres":
            return PostgresStrategy(db_config)
        elif db_type == "mysql":
            return MySQLStrategy(db_config)
        else:
            raise ValueError(f"不支持的数据库类型: {db_type}，支持的类型为'postgres'和'mysql'")


#### 嵌入生成器（保持不变）
class BGEEmbedding:
    def __init__(self, model_name: str, base_url: str):
        self.model_name = model_name
        self.base_url = base_url
        logger.info(f"初始化BGE嵌入模型: {model_name}")

    def generate_embedding(self, text: str) -> List[float]:
        try:
            if not text.strip():
                return [0.0] * 1024  # 默认零向量

            response = requests.post(
                f"{self.base_url}/api/embeddings",
                json={"model": self.model_name, "prompt": text},
                timeout=30
            )
            response.raise_for_status()
            data = response.json()

            if isinstance(data, dict) and "embedding" in data:
                return data["embedding"]
            elif isinstance(data, list) and len(data) > 0 and "embedding" in data[0]:
                return data[0]["embedding"]
            else:
                logger.warning(f"无法识别的嵌入响应格式: {data}")
                return [0.0] * 1024
        except Exception as e:
            logger.error(f"生成嵌入向量失败: {str(e)}")
            return [0.0] * 1024


#### 核心Vanna类（依赖策略模式）
class CustomVanna:
    def __init__(
            self,
            llm_model: str,
            embedding_model: str,
            ollama_base_url: str,
            db_config: dict,
            database_strategy: DatabaseStrategy  # 接收策略实例而非直接配置
    ):
        self.llm_model = llm_model
        self.embedding_model_name = embedding_model
        self.ollama_base_url = ollama_base_url
        self.db_config = db_config
        self.database_strategy = database_strategy  # 数据库策略实例
        self.vanna_knowledge = db_config.get("db_ref_docs")
        logger.info(f"数据库关联向量集合文档:{self.vanna_knowledge}")

        # 初始化组件
        self.embedding_generator = BGEEmbedding(
            model_name=embedding_model,
            base_url=ollama_base_url
        )

        # 初始化ChromaDB向量存储
        self.chroma_client = chromadb.PersistentClient(path="./chroma_db")
        try:
            self.collection = self.chroma_client.get_collection(self.vanna_knowledge)
            logger.info("加载现有知识库集合")
        except:
            self.collection = self.chroma_client.create_collection(self.vanna_knowledge)
            logger.info("创建新知识库集合")

        # 初始化知识库计数器
        self.knowledge_count = self.collection.count()
        logger.info(f"知识库初始化完成，现有 {self.knowledge_count} 条记录")

    def generate_embedding(self, data: str) -> List[float]:
        return self.embedding_generator.generate_embedding(data)

    # 以下方法（add_ddl、add_documentation等）保持不变
    def add_ddl(self, ddl: str):
        if not ddl.strip():
            logger.warning("尝试添加空DDL")
            return False

        embedding = self.generate_embedding(ddl)
        doc_id = f"ddl_{self.knowledge_count}"
        self.collection.add(
            documents=[ddl],
            embeddings=[embedding],
            metadatas=[{"type": "ddl"}],
            ids=[doc_id]
        )
        self.knowledge_count += 1
        logger.info(f"添加DDL: {ddl[:50]}...")
        return True

    def add_documentation(self, doc: str):
        if not doc.strip():
            logger.warning("尝试添加空文档")
            return False

        embedding = self.generate_embedding(doc)
        doc_id = f"doc_{self.knowledge_count}"
        self.collection.add(
            documents=[doc],
            embeddings=[embedding],
            metadatas=[{"type": "documentation"}],
            ids=[doc_id]
        )
        self.knowledge_count += 1
        logger.info(f"添加文档: {doc[:50]}...")
        return True

    def add_question_sql(self, question: str, sql: str):
        if not question.strip() or not sql.strip():
            logger.warning("尝试添加空问题或SQL")
            return False

        data = f"Q: {question}\nA: {sql}"
        embedding = self.generate_embedding(data)
        doc_id = f"sql_{self.knowledge_count}"
        self.collection.add(
            documents=[data],
            embeddings=[embedding],
            metadatas=[{"type": "sql_pair", "question": question, "sql": sql}],
            ids=[doc_id]
        )
        self.knowledge_count += 1
        logger.info(f"添加问题-SQL对: {question[:50]}...")
        return True

    def get_related_ddl(self, question: str) -> str:
        if not question.strip():
            return ""

        try:
            embedding = self.generate_embedding(question)
            results = self.collection.query(
                query_embeddings=[embedding],
                n_results=1,
                where={"type": "ddl"}
            )
            return results['documents'][0][0] if results['documents'] else ""
        except Exception as e:
            logger.error(f"获取相关DDL失败: {str(e)}")
            return ""

    def get_related_documentation(self, question: str) -> str:
        if not question.strip():
            return ""

        try:
            embedding = self.generate_embedding(question)
            results = self.collection.query(
                query_embeddings=[embedding],
                n_results=1,
                where={"type": "documentation"}
            )
            return results['documents'][0][0] if results['documents'] else ""
        except Exception as e:
            logger.error(f"获取相关文档失败: {str(e)}")
            return ""

    def get_similar_question_sql(self, question: str) -> str:
        if not question.strip():
            return ""

        try:
            embedding = self.generate_embedding(question)
            results = self.collection.query(
                query_embeddings=[embedding],
                n_results=3,
                where={"type": "sql_pair"}
            )
            return "\n".join(results['documents'][0]) if results['documents'] else ""
        except Exception as e:
            logger.error(f"获取相似问题-SQL失败: {str(e)}")
            return ""

    def extract_sql_from_text(self, text):
        db_type = self.db_config.get("db_type")
        logger.info(f"db_type: {db_type}")
        if db_type == "mysql":
            return self._extract_sql_from_text_mysql(text)
        elif db_type == "postgres" :
            return self._extract_sql_from_text_postgres(text)


    def generate_sql(self, question: str) -> str:
        if not question.strip():
            return "SELECT '问题不能为空' AS error;"

        try:
            ddl = self.get_related_ddl(question) or ""
            doc = self.get_related_documentation(question) or ""
            examples = self.get_similar_question_sql(question) or ""

            # 提示词可根据数据库类型微调（如注明是PostgreSQL还是MySQL SQL）
            prompt = (
                f"### 数据库类型：{self.database_strategy.db_type}\n"
                f"### 数据库结构：\n{ddl}\n\n"
                f"### 相关文档：\n{doc}\n\n"
                f"### 参考示例：\n{examples}\n\n"
                f"### 问题：{question}\n生成 {self.database_strategy.db_type} SQL:"
            )

            url = f"{self.ollama_base_url}/api/generate"
            payload = {
                "model": self.llm_model,
                "prompt": prompt,
                "stream": False,
                "options": {
                    "temperature": 0.3,
                    "num_ctx": 4096
                }
            }

            response = requests.post(url, json=payload)
            response.raise_for_status()
            result = response.json()
            generated_sql = result["response"].strip()

            # 清理格式标记
            if generated_sql.startswith("```sql"):
                generated_sql = generated_sql.split("```sql")[1].split("```")[0].strip()
            if generated_sql.startswith("```mysql"):
                generated_sql = generated_sql.split("```mysql")[1].split("```")[0].strip()
            return generated_sql
        except Exception as e:
            logger.error(f"生成SQL失败: {str(e)}")
            raise RuntimeError(f"无法生成SQL: {str(e)}")

    def get_knowledge_count(self) -> int:
        return self.collection.count()

    def run_sql(self, sql: str) -> pd.DataFrame:
        """使用当前数据库策略执行SQL"""
        logger.info(f"self.database_strategy:{self.database_strategy}")
        engine = self.database_strategy.create_engine()
        logger.info(f"执行SQL: {sql}")
        try:
            # with engine.connect() as connection:
            #     result = pd.read_sql_query(exec_sql, connection)
            #     logger.info(f"查询返回 {len(result)} 行数据")
            #
            #     head_tail = pd.concat([result.head(10)])
            #     logger.info(f"数据首尾样本:\r\n{head_tail.to_string()}")
            result = self.database_strategy.run_sql(sql)
            logger.info(f"查询返回 {len(result)} 行数据")
            head_tail = pd.concat([result.head(10)])
            logger.info(f"数据首尾样本:\r\n{head_tail.to_string()}")
            result.to_csv('report_stats.csv', index=False)
            logger.info("完整数据已保存到 report_stats.csv")
            engine.dispose()
            logger.info("数据库引擎已关闭")
            return head_tail.to_dict(orient='records')
        except Exception as e:
            logger.error(f"查询执行错误: {str(e)}")
            raise RuntimeError(f"查询执行错误: {str(e)}")

    def _extract_sql_from_text_mysql(self, text):
        start_marker = "```mysql"
        end_marker = "```"

        start_idx = text.find(start_marker)
        if start_idx == -1:
            # 匹配 ```sql
            return self._extract_sql_from_text_postgres(text)

        end_idx = text.find(end_marker, start_idx + len(start_marker))
        if end_idx == -1:
            return None

        sql = text[start_idx + len(start_marker):end_idx].strip()
        select_index = sql.lower().find("select")
        if select_index != -1:
            sql = sql[select_index:].strip()
        return sql.replace('\n', ' ').strip()

    def _extract_sql_from_text_postgres(self, text):
        start_marker = "```sql"
        end_marker = "```"

        start_idx = text.find(start_marker)
        if start_idx == -1:
            return None

        end_idx = text.find(end_marker, start_idx + len(start_marker))
        if end_idx == -1:
            return None

        sql = text[start_idx + len(start_marker):end_idx].strip()
        select_index = sql.lower().find("select")
        if select_index != -1:
            sql = sql[select_index:].strip()
        return sql.replace('\n', ' ').strip()