import os
import logging
import requests
import chromadb
from typing import List


# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

# 确保必要的目录存在
os.makedirs("chroma_db", exist_ok=True)
os.makedirs("data", exist_ok=True)

# 自定义BGE嵌入生成器
class BGEEmbedding:
    def __init__(self, model_name: str, base_url: str):
        self.model_name = model_name
        self.base_url = base_url
        logger.info(f"初始化BGE嵌入模型: {model_name}")

    def generate_embedding(self, text: str) -> List[float]:
        try:
            # 确保文本不为空
            if not text.strip():
                return [0.0] * 1024  # 返回默认长度的零向量
            
            response = requests.post(
                f"{self.base_url}/api/embeddings",
                json={"model": self.model_name, "prompt": text},
                timeout=30
            )
            response.raise_for_status()
            data = response.json()
            
            # 检查响应格式并提取嵌入向量
            if isinstance(data, dict) and "embedding" in data:
                return data["embedding"]
            elif isinstance(data, list) and len(data) > 0 and "embedding" in data[0]:
                return data[0]["embedding"]
            else:
                logger.warning(f"无法识别的嵌入响应格式: {data}")
                # 返回默认长度的零向量
                return [0.0] * 1024
        except Exception as e:
            logger.error(f"生成嵌入向量失败: {str(e)}")
            # 返回默认长度的零向量
            return [0.0] * 1024

# 实现自定义Vanna类
class CustomVanna:
    def __init__(self, llm_model: str, embedding_model: str, ollama_base_url: str, vanna_knowledge: str):
        self.llm_model = llm_model
        self.embedding_model_name = embedding_model
        self.ollama_base_url = ollama_base_url
        self.vanna_knowledge = vanna_knowledge
        
        # 初始化组件
        # self.db = CustomPostgres(db_config)
        self.embedding_generator = BGEEmbedding(
            model_name=embedding_model,
            base_url=ollama_base_url
        )
        
        # 初始化ChromaDB向量存储
        self.chroma_client = chromadb.PersistentClient(path="./chroma_db")
        
        # 安全地获取或创建集合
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
        """生成文本嵌入向量"""
        return self.embedding_generator.generate_embedding(data)
    
    def add_ddl(self, ddl: str):
        """添加DDL到知识库"""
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
        """添加文档到知识库"""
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
        """添加问题-SQL对到知识库"""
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
        """获取相关的DDL"""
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
        """获取相关的文档"""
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
        """获取相似的问题-SQL对"""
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
    
    def get_knowledge_count(self) -> int:
        """获取知识库记录数"""
        return self.collection.count()

