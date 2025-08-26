from typing import Dict, List, Optional, Any
from bson.objectid import ObjectId
import datetime
import logging
import hashlib
import traceback
from mongoengine import Q
from app.models import KnowledgeFile, Chunk as ChunksDocument
from app.utils.chunking import process_minio_file
from app.utils.mongodb_manager import MongoDBChunkManager
from app.utils.embedding import VectorService
from app.utils.file_handler import UploadFile
from app.config import settings

logger = logging.getLogger(__name__)


class ChunkService:
    """Chunk服务类，封装分块相关的数据库操作和业务逻辑"""

    def __init__(self):
        """初始化服务，创建所需工具类实例"""
        self.kb_bucket_name = settings.KB_BUCKET_NAME
        self.upload_file = UploadFile()
        self.mongodb_manager = MongoDBChunkManager()

    def _build_query(self, params: Dict[str, Any]) -> Q:
        """构建查询条件的私有辅助函数"""
        query = Q()
        if params.get('chunk_id'):
            query &= Q(chunk_id=params['chunk_id'])
        if params.get('file_id'):
            query &= Q(file_id=params['file_id'])
        if params.get('id'):
            query &= Q(id=ObjectId(params['id']))
        # 可根据需要添加更多查询条件
        return query

    def find_chunks_by_params(self, params: Dict[str, Any]) -> List[ChunksDocument]:
        """根据参数查询分块列表"""
        logger.info("查询分块: find_chunks_by_params")
        try:
            query = self._build_query(params)
            logger.info(f"查询条件: {query}")
            return ChunksDocument.objects(query)
        except Exception as e:
            logger.error(f"查询分块失败: {str(e)}", exc_info=True)
            raise

    def process_knowledge_file(self, data: Dict[str, Any]) -> List[str]:
        """
        处理知识文件：下载、分块、存储到MongoDB和向量数据库
        """
        try:
            knowledge_file_id = data.get('file_id')
            collection_name = data.get('collection_name')
            file_name = data.get('file_name')
            logger.info(f"开始处理知识文件: {knowledge_file_id}")

            # 获取文件记录并更新状态
            knowledge_file = KnowledgeFile.objects.get(id=ObjectId(knowledge_file_id))
            knowledge_file.status = 'processing'
            knowledge_file.save()
            logger.info(f"文件状态更新为处理中: {knowledge_file.file_name}")

            # 初始化向量服务
            vector_service = VectorService(collection_name)

            # 下载文件
            chunk_content = self.upload_file.download_file(self.kb_bucket_name, knowledge_file.file_name)
            logger.info("文件下载成功")

            # 提取文本内容
            logger.info("开始提取文本内容")
            logger.info(f"文本提取完成，长度: {len(chunk_content)} 字符")

            # 分片处理
            logger.info("开始分片处理")
            chunks = process_minio_file(file_name, chunk_content)
            logger.info(f"分片完成，共 {len(chunks)} 个分片")

            # 存储分片到MongoDB并向量化
            successful_chunks = 0
            chunks_document = []
            for i, chunk in enumerate(chunks):
                try:
                    # 确保分片内容是字符串
                    chunk_text = chunk.get('text', '')
                    if not isinstance(chunk_text, str):
                        if hasattr(chunk_text, 'tolist'):  # 处理numpy数组
                            chunk_text = ' '.join(map(str, chunk_text.tolist()))
                        else:
                            chunk_text = str(chunk_text)

                    # 创建文本分片
                    chunks_obj = self.create_text_chunk(
                        str(knowledge_file_id),
                        i,
                        chunk_text
                    )
                    chunk_id = chunks_obj.chunk_id
                    chunks_document.append(chunks_obj.file_id)
                    logger.debug(f"创建分片 {i} - ID: {chunk_id}")

                    # 添加到向量数据库
                    vector_service.add_chunk_vector(
                        chunk_id,
                        chunk_text,
                        metadata={
                            "file_id": str(knowledge_file_id),
                            "chunk_index": i,
                            "file_name": knowledge_file.file_name
                        }
                    )
                    successful_chunks += 1
                except Exception as chunk_error:
                    logger.error(f"分片 {i} 处理失败: {str(chunk_error)}")
                    # 记录错误但继续处理其他分片

            # 更新文件状态
            knowledge_file.chunk_count = successful_chunks
            knowledge_file.status = 'processed' if successful_chunks > 0 else 'partial_error'
            knowledge_file.save()
            logger.info(f"文件处理完成: {knowledge_file.file_name}, 成功分片数: {successful_chunks}/{len(chunks)}")
            return chunks_document
        except Exception as e:
            logger.error(f"文件处理错误: {str(e)}\n{traceback.format_exc()}")
            raise  # 重新抛出异常以触发重试

    def create_text_chunk(self, file_id: str, chunk_index: int, text: str) -> ChunksDocument:
        """创建文本分片并保存到数据库"""
        try:
            chunk_id = f"{file_id}_{chunk_index}"
            content_hash = hashlib.sha256(text.encode('utf-8')).hexdigest()

            # 创建新文档
            chunks = ChunksDocument(
                id=ObjectId(),
                chunk_id=chunk_id,
                file_id=file_id,
                chunk_index=chunk_index,
                chunk_type="text",
                chunk_content=text,
                chunk_hash=content_hash,
                created_time=datetime.datetime.utcnow(),
                updated_time=datetime.datetime.utcnow(),
            )

            # 保存到数据库
            chunks.save(force_insert=True)
            logger.info(f"文本分片创建成功: {chunk_id}")
            return chunks

        except Exception as e:
            logger.error(f"创建文本分片失败: {str(e)}", exc_info=True)
            raise

    def update_chunk_vector(self, chunk_id: str, new_text: str) -> bool:
        """更新分块内容及其向量表示"""
        try:
            logger.info(f"开始更新分块向量: {chunk_id}")

            # 初始化向量服务
            vector_service = VectorService()

            # 更新MongoDB
            self.mongodb_manager.update_text_chunk(chunk_id, new_text)
            logger.debug("MongoDB 更新成功")

            # 更新向量数据库
            vector_service.update_chunk_vector(chunk_id, new_text)
            logger.debug("向量数据库更新成功")

            logger.info(f"分块向量更新完成: {chunk_id}")
            return True
        except Exception as e:
            logger.error(f"分块更新错误: {str(e)}\n{traceback.format_exc()}")
            raise  # 重新抛出异常以触发重试
