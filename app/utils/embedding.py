from chromadb.utils.embedding_functions import OllamaEmbeddingFunction
from app.models import LLMProvider
from app.config import Settings
import chromadb
import numpy as np
import logging


logger = logging.getLogger(__name__)


class VectorService:
    def __init__(self,collection_name,llmProvider:LLMProvider = None):
        # 配置
        if llmProvider is None:
            self.ollama_endpoint = Settings.OLLAMA_BASE_URL
            self.embedding_model = Settings.EMBEDDING_MODEL
        else:
            self.ollama_endpoint = llmProvider.base_url
            self.embedding_model = llmProvider.model_name
            logger.info(f"llmProvider.base_url:{llmProvider.base_url}, llmProvider.model_name:{llmProvider.model_name}")
        self.llmProvider = llmProvider
        self.collection_name = collection_name

        # 初始化ChromaDB
        self.chroma_client = chromadb.PersistentClient(path="./chroma_db")
        # 初始化集合
        self.collection = self._get_or_create_collection()  # 初始化集合
        # 原始Ollama嵌入函数
        self.original_ollama_ef = OllamaEmbeddingFunction(
            model_name=self.embedding_model,
            url=f"{self.ollama_endpoint}/api/embeddings"
        )

        # 创建一个带有name属性的嵌入函数类，使用与已存在集合相同的名称"ollama"
        class WrappedEmbeddingFunction:
            def __init__(self, original_ef, name="ollama"):  # 名称改为"ollama"以匹配已存在的配置
                self.original_ef = original_ef
                self._name = name  # 存储名称属性

            def __call__(self, texts):
                # 调用原始嵌入函数
                embeddings = self.original_ef(texts)

                # 转换为Python列表
                if isinstance(embeddings, np.ndarray):
                    return embeddings.tolist()
                if isinstance(embeddings, list) and len(embeddings) > 0 and isinstance(embeddings[0], np.ndarray):
                    return [emb.tolist() for emb in embeddings]
                return embeddings

            def name(self):
                # 提供name方法，返回与已存在集合相同的名称
                return self._name

        # 检查集合是否已存在
        try:
            # 尝试获取已存在的集合，不指定新的嵌入函数
            self.collection = self.chroma_client.get_collection(name=self.collection_name)
            # 如果需要使用自定义嵌入函数，可以在这里进行设置
            self.ollama_ef = WrappedEmbeddingFunction(self.original_ollama_ef)
        except ValueError:
            # 如果集合不存在，则创建新集合并指定嵌入函数
            self.ollama_ef = WrappedEmbeddingFunction(self.original_ollama_ef)
            self.collection = self.chroma_client.get_or_create_collection(
                name=self.collection_name,
                embedding_function=self.ollama_ef
            )

    def _get_or_create_collection(self):
        """判断集合是否存在，存在则获取，不存在则创建"""
        # 枚举所有集合，获取名称列表
        existing_collections = self.chroma_client.list_collections()
        existing_names = [col.name for col in existing_collections]

        # 判断目标集合是否存在
        if self.collection_name in existing_names:
            # 存在：获取已有集合
            logger.info(f"集合 '{self.collection_name}' 已存在，直接获取")
            return self.chroma_client.get_collection(name=self.collection_name)
        else:
            # 不存在：创建新集合（可指定嵌入函数）
            logger.info(f"集合 '{self.collection_name}' 不存在，创建新集合")
            # 若需要自定义嵌入函数，可在此处传入 embedding_function 参数
            return self.chroma_client.create_collection(
                name=self.collection_name,
                # embedding_function=your_embedding_function  # 可选：指定嵌入函数
            )

    def get_embedding(self, text):
        """获取文本嵌入向量"""
        try:
            return self.ollama_ef([text])[0]
        except Exception as e:
            logger.error(f"Embedding generation error: {str(e)}")
            return None

    def add_chunk_vector(self, chunk_id, text, metadata=None):
        """添加分片向量"""
        embedding = self.get_embedding(text)
        if not embedding:
            return False

        metadata = metadata or {"chunk_id": chunk_id}
        self.collection.add(
            ids=[chunk_id],
            embeddings=[embedding],
            documents=[text],
            metadatas=[metadata]
        )
        return True

    def update_chunk_vector(self, chunk_id, new_text):
        """更新分片向量"""
        embedding = self.get_embedding(new_text)
        if not embedding:
            return False

        self.collection.update(
            ids=[chunk_id],
            embeddings=[embedding],
            documents=[new_text]
        )
        return True

    def delete_chunk_vector(self, chunk_id):
        """删除分片向量"""
        self.collection.delete(ids=[chunk_id])

    # 在VectorService中添加方法检查存储情况
    def check_vector_storage(self, file_id):
        """检查指定file_id的向量是否存储成功"""
        # 1. 检查Chroma集合是否存在及基本信息
        collections = self.chroma_client.list_collections()
        target_collection = next(
            (col for col in collections if col.name == self.collection_name),
            None
        )
        if not target_collection:
            logger.error("Chroma集合 'knowledge_chunks' 不存在，向量存储失败")
            return None

        # 统计集合中文档总数
        total_docs = self.collection.count()
        logger.info(f"Chroma集合总文档数: {total_docs}")

        # 按file_id查询存储的文档
        results = self.collection.get(
            where={"file_id": file_id},  # 匹配存储时的元数据
            include=["documents", "metadatas", "embeddings"]
        )
        logger.info(f"file_id={file_id}的存储文档数: {len(results['ids'])}")
        # 打印前1条文档确认内容
        if results["ids"]:
            logger.info(f"第一条文档内容: {results['documents'][0]}")
            logger.info(f"第一条文档元数据: {results['metadatas'][0]}")
        return results

    # 在 VectorService 中正确实现 search_similar
    def search_similar(self, query_embedding, top_k=5, file_id=None, max_distance=1.2):
        """
        检索相似向量
        :param query_embedding: 查询向量（Python列表）
        :param top_k: 返回最相似的数量
        :param file_id: 过滤指定文件的分片（可选）
        :param max_distance: 最大距离阈值（值越小越相似，根据模型调整）
        :return: 相似分片列表
        """
        try:
            # 构建过滤条件（仅当file_id存在时）
            where_clause = {"file_id": file_id} if file_id else {}

            # 调用Chroma查询（关键参数修正）
            results = self.collection.query(
                query_embeddings=[query_embedding],  # 必须用列表包裹（支持多查询）
                n_results=top_k,  # 返回top_k个结果
                where=where_clause,  # 过滤指定文件
                include=["documents", "metadatas", "distances"]  # 返回必要信息
            )

            # 解析结果（处理多查询结构，取第一个查询的结果）
            similar_chunks = []
            # 结果格式：results['documents'] = [[doc1, doc2...], ...]（外层是查询索引）
            for i in range(len(results['documents'][0])):
                doc = results['documents'][0][i]
                metadata = results['metadatas'][0][i]
                distance = results['distances'][0][i]  # 获取原始距离值
                logger.info(f"原始结果 {i} - 距离: {distance}, 文本: {doc[:50]}")  # 打印距离

                # 过滤距离过大的结果（仅保留距离≤max_distance的）
                if distance <= max_distance:
                    similar_chunks.append({
                        "text": doc,
                        "metadata": metadata,
                        "distance": distance
                    })

            logger.info(f"检索到 {len(similar_chunks)} 个相似分片（原始返回 {len(results['documents'][0])} 个）")
            return similar_chunks
        except Exception as e:
            logger.error(f"search_similar 错误: {str(e)}")
            return []