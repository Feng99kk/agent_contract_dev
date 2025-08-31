from fastapi import Depends, status, UploadFile, File, Form
from typing import Dict, Any, List, Optional
from bson.objectid import ObjectId
import requests
import nltk
from datetime import datetime

from .base_router import BaseRouter
from ..dependencies import get_db
from ..services.knowledge_file_service import KnowledgeFileService
from ..services.chunk_service import ChunkService
from ..services.llm_provider_service import LLMProviderService
from ..schemas.common import ApiResponse
from ..utils.db_utils import paginate_query
from ..utils.embedding import VectorService
from ..utils.file_handler import UploadFile as FileUploader
from ..utils.mongodb_manager import MongoDBChunkManager
from ..config import settings
from ..models import LLMProvider
from ..exceptions import (
    NotFoundException,
    DatabaseException,
    ValidationException,
    UnsupportedFileTypeException
)
import logging

logger = logging.getLogger(__name__)
chunk_service = ChunkService()
knowledge_file_service = KnowledgeFileService()
llm_provider_service = LLMProviderService()

# 配置
KB_BUCKET_NAME = settings.KB_BUCKET_NAME

# 确保nltk punkt数据已下载
try:
    nltk.data.find('tokenizers/punkt')
except LookupError:
    nltk.download('punkt')

# 支持的文件类型
SUPPORTED_EXTENSIONS = {
    'pdf': 'application/pdf',
    'doc': 'application/msword',
    'docx': 'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
    'xls': 'application/vnd.ms-excel',
    'xlsx': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
    'txt': 'text/plain',
    'sql': 'text/sql',
    'json': 'application/json',
    'md': 'text/markdown'
}


class ChunkRouter(BaseRouter):
    def __init__(self):
        logger.info("Initializing ChunkRouter")
        super().__init__()
        self.router = self._register_routes()

    def _register_routes(self):
        """注册所有路由处理方法并添加Swagger文档注解"""
        # 上传知识文件
        self.router.post(
            "/uploadKnowledgeFile",
            response_model=ApiResponse,
            status_code=status.HTTP_201_CREATED,
            summary="上传知识文件",
            description="上传文档文件（如PDF、TXT等）到系统，用于后续解析和处理",
            tags=["知识管理"]
        )(self.upload_knowledge_file)

        # 解析文件
        self.router.post(
            "/parseFile",
            response_model=ApiResponse,
            summary="解析知识文件",
            description="对已上传的文件进行解析，提取文本内容并分割为可索引的片段",
            tags=["知识管理"]
        )(self.parse_file)

        # 分页查询文档片段
        self.router.post(
            "/queryChunksList",
            response_model=ApiResponse,
            summary="分页查询文档片段",
            description="分页查询已解析的文档片段列表，支持按文件ID、关键词等条件筛选",
            tags=["文档片段管理"]
        )(self.query_chunks_list)

        # 按参数查询文档片段
        self.router.post(
            "/findChunksByParam",
            response_model=ApiResponse,
            summary="按参数查询文档片段",
            description="根据指定参数（如文件ID、内容关键词）查询匹配的文档片段",
            tags=["文档片段管理"]
        )(self.find_chunks_by_param)

        # 获取文档片段详情
        self.router.post(
            "/getChunks",
            response_model=ApiResponse,
            summary="获取文档片段详情",
            description="根据片段ID或文件ID获取具体的文档片段内容",
            tags=["文档片段管理"]
        )(self.get_chunks)

        # 保存文档片段
        self.router.post(
            "/saveChunks",
            response_model=ApiResponse,
            summary="保存文档片段",
            description="手动创建或更新文档片段信息",
            tags=["文档片段管理"]
        )(self.save_chunks)

        # 删除文档片段
        self.router.post(
            "/deleteChunks",
            response_model=ApiResponse,
            summary="删除文档片段",
            description="根据片段ID或文件ID批量删除文档片段",
            tags=["文档片段管理"]
        )(self.delete_chunks)

        # 执行RAG查询
        self.router.post(
            "/queryRag",
            response_model=ApiResponse,
            summary="执行RAG查询",
            description="基于检索增强生成（RAG）技术，结合知识片段回答用户查询",
            tags=["智能查询"]
        )(self.query_rag)

        return self.router

    def build_param(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """构建查询参数的辅助函数"""
        params = {}
        if data.get('file_id'):
            params['file_id'] = ObjectId(data.get('file_id'))
        if data.get('id'):
            params['id'] = ObjectId(data.get('id'))
        if data.get('chunk_id'):
            params['chunk_id'] = data.get('chunk_id')
        return params

    def _to_dict(self, obj: Dict[str, Any]) -> Dict[str, Any]:
        """转换对象ID为字符串"""
        if 'id' in obj:
            obj['id'] = str(obj.get('id'))
        if '_id' in obj:
            obj['_id'] = str(obj.get('_id'))
        if 'file_id' in obj:
            obj['file_id'] = str(obj.get('file_id'))
        if 'chunk_id' in obj:
            obj['chunk_id'] = str(obj.get('chunk_id'))
        return obj

    async def upload_knowledge_file(
            self,
            file: UploadFile = File(...),
            collection_name: str = Form(...),
            created_by: int = Form(...)
    ):
        """上传知识文件并创建记录"""
        try:
            if not file:
                raise ValidationException("No file provided")

            # 获取文件后缀并验证
            file_extension = file.filename.split('.')[-1].lower() if file.filename else ''
            if file_extension not in SUPPORTED_EXTENSIONS:
                raise UnsupportedFileTypeException(f"Unsupported file type: {file_extension}")

            # 上传文件到存储
            uploaded_file = FileUploader()
            uploaded_object = uploaded_file.upload_file(file, KB_BUCKET_NAME)  # 假设upload_file方法已适配FastAPI的UploadFile

            if not uploaded_object:
                raise DatabaseException("Failed to upload file")

            # 创建数据库记录
            knowledge_file_param = {
                "collection_name": collection_name,
                "file_name": uploaded_object.get('stored_filename'),
                "file_type": file_extension,
                "minio_path": uploaded_object.get('file_url'),
                "chunk_strategy": 'adaptive',
                "status": 'uploaded',
                "created_by": created_by
            }

            knowledge_file = knowledge_file_service.save_knowledge_file(knowledge_file_param)
            logger.info(f"Uploaded knowledge file: {knowledge_file.id}")

            return ApiResponse(
                status=200,
                message="File uploaded successfully",
                data=knowledge_file.to_dict()
            )
        except ValidationException as e:
            raise
        except UnsupportedFileTypeException as e:
            raise
        except Exception as e:
            logger.error(f"Error uploading knowledge file: {str(e)}", exc_info=True)
            raise DatabaseException("Failed to upload knowledge file") from e

    async def parse_file(
            self,
            data: Dict[str, Any]
    ):
        """解析文件并生成 chunks"""
        try:
            file_id = data.get('file_id')
            if not file_id:
                raise ValidationException("file_id is required")

            # 处理文件解析
            ChunkService.process_knowledge_file(data)

            # 查询解析后的 chunks
            queryset = chunk_service.find_chunks_by_params({"file_id": file_id})
            dict_list = [obj.to_dict() for obj in queryset]

            return ApiResponse(
                status=200,
                message="File parsed successfully",
                data=dict_list
            )
        except ValidationException as e:
            raise
        except Exception as e:
            logger.error(f"Error parsing file: {str(e)}", exc_info=True)
            raise DatabaseException("Failed to parse file") from e

    async def query_chunks_list(
            self,
            data: Dict[str, Any],
            db=Depends(get_db)
    ):
        """分页查询 chunks 列表"""
        try:
            logger.info("call query_chunks_list")

            # 处理分页参数
            ui_page = data.get('page', {})
            params = self.build_param(data)

            # 获取分页数据
            queryset, ui_page = paginate_query('chunks', ui_page, params)

            # 转换为字典列表并返回结果
            dict_list = [self._to_dict(item) for item in queryset]
            return ApiResponse(
                status=200,
                message="success",
                data=dict_list,
                page=ui_page
            )
        except Exception as e:
            logger.error(f"Error querying chunks list: {str(e)}", exc_info=True)
            raise DatabaseException("Failed to query chunks list") from e

    async def find_chunks_by_param(
            self,
            data: Dict[str, Any]
    ):
        """根据参数查询 chunks"""
        try:
            logger.info("call find_chunks_by_param")
            queryset = chunk_service.find_chunks_by_params(data)
            dict_list = [obj.to_dict() for obj in queryset]
            return ApiResponse(
                status=200,
                message="success",
                data=dict_list  # data字段填充工作流详情
            )
        except Exception as e:
            logger.error(f"Error finding chunks by param: {str(e)}", exc_info=True)
            raise DatabaseException("Failed to find chunks by parameters") from e

    async def get_chunks(
            self,
            data: Dict[str, Any]
    ):
        """获取特定 chunk 详情"""
        try:
            chunk_id = data.get('chunk_id')
            if not chunk_id:
                raise ValidationException("chunk_id is required")

            # 获取 chunk
            chunk_manager = MongoDBChunkManager()
            chunk = chunk_manager.get_chunk(chunk_id)

            if not chunk:
                raise NotFoundException(f"Chunk with ID {chunk_id} not found")

            return ApiResponse(
                status=200,
                message="success",
                data=self._to_dict(chunk)
            )
        except ValidationException as e:
            raise
        except NotFoundException as e:
            raise
        except Exception as e:
            logger.error(f"Error getting chunk: {str(e)}", exc_info=True)
            raise DatabaseException("Failed to retrieve chunk") from e

    async def save_chunks(
            self,
            data: Dict[str, Any]
    ):
        """保存/更新 chunk"""
        try:
            chunk_id = data.get('chunk_id')
            new_text = data.get('chunk_text')

            if not chunk_id or not new_text:
                raise ValidationException("chunk_id and chunk_text are required")

            # 触发更新逻辑（可改为异步任务）
            # update_chunk_vector.delay(chunk_id, new_text)
            logger.info(f"Chunk update triggered: {chunk_id}")

            return ApiResponse(
                status=200,
                message="update started",
                data={"chunk_id": chunk_id}
            )
        except ValidationException as e:
            raise
        except Exception as e:
            logger.error(f"Error saving chunk: {str(e)}", exc_info=True)
            raise DatabaseException("Failed to save chunk") from e

    async def delete_chunks(
            self,
            data: Dict[str, Any]
    ):
        """删除 chunk 及其向量"""
        try:
            chunk_id = data.get('chunk_id')
            if not chunk_id:
                raise ValidationException("chunk_id is required")

            # 删除数据库中的 chunk
            chunk_manager = MongoDBChunkManager()
            chunk_manager.delete_chunk(chunk_id)

            # 删除向量数据库中的关联向量
            vector_service = VectorService()
            vector_service.delete_chunk_vector(chunk_id)

            return ApiResponse(
                status=200,
                message="Chunk deleted successfully",
                data={"chunk_id": chunk_id}
            )
        except ValidationException as e:
            raise
        except Exception as e:
            logger.error(f"Error deleting chunk: {str(e)}", exc_info=True)
            raise DatabaseException("Failed to delete chunk") from e

    async def query_rag(
            self,
            data: Dict[str, Any]
    ):
        """执行 RAG 查询"""
        try:
            logger.info("calling method: query_rag")

            # 验证必要参数
            question = data.get('question')
            top_k = data.get('top_k')

            if not question or not top_k:
                raise ValidationException("question and top_k are required")

            file_id = data.get('file_id')
            collection_name = data.get('collection_name')
            max_distance = data.get('max_distance', 1.2)
            provider_id = data.get('provider_id')

            # 初始化向量服务
            vector_service = VectorService(collection_name)

            # 生成问题向量
            question_embedding = vector_service.get_embedding(question)
            if not question_embedding:
                raise DatabaseException("Failed to generate question embedding")

            # 验证向量格式
            if not isinstance(question_embedding, list) or len(question_embedding) != 1024:
                raise DatabaseException(f"Invalid embedding (length: {len(question_embedding)})")

            logger.info(f"Valid query embedding, length: {len(question_embedding)}")

            # 向量搜索相似 chunk
            context_chunks = vector_service.search_similar(
                question_embedding,
                top_k=top_k,
                file_id=file_id,
                max_distance=max_distance
            )
            logger.info(f"Found {len(context_chunks)} similar chunks")

            # 构建上下文
            context_text = "\n\n".join([chunk.get('text', '') for chunk in context_chunks])

            # 获取 LLM 提供者
            if provider_id:
                providers = llm_provider_service.find_llm_provider_by_param({"id": provider_id})
                provider = providers[0] if providers else None
            else:
                providers = llm_provider_service.find_llm_provider_by_param({"is_default": True})
                provider = providers[0] if providers else None

            if not provider:
                raise NotFoundException("No LLM provider configured")

            # 调用相应的 LLM 服务
            if provider.provider_type == 'OLLAMA':
                response = await self._query_ollama(provider, question, context_text)
            elif provider.provider_type == 'OPENAI':
                response = await self._query_openai(provider, question, context_text)
            elif provider.provider_type == 'SILICONFLOW':
                response = await self._query_siliconflow(provider, question, context_text)
            else:
                raise UnsupportedFileTypeException(f"Unsupported provider: {provider.provider_type}")

            return ApiResponse(
                status=200,
                message="success",
                data={
                    "answer": response,
                    "context_chunks": context_chunks,
                    "provider": provider.provider_type,
                    "model": provider.model_name
                }
            )
        except ValidationException as e:
            raise
        except NotFoundException as e:
            raise
        except UnsupportedFileTypeException as e:
            raise
        except Exception as e:
            logger.error(f"RAG query error: {str(e)}", exc_info=True)
            raise DatabaseException("Failed to execute RAG query") from e

    async def _query_ollama(self, provider: LLMProvider, question: str, context: str) -> str:
        """调用 Ollama 模型"""
        try:
            url = f"{provider.base_url}/api/generate"
            prompt = f"""基于以下上下文信息：
            {context}
            
            请回答以下问题：
            {question}
            """

            payload = {
                "model": provider.model_name,
                "prompt": prompt,
                "stream": False
            }

            response = requests.post(url, json=payload, timeout=30)
            response.raise_for_status()
            return response.json().get('response', '')
        except requests.RequestException as e:
            logger.error(f"Ollama query error: {str(e)}")
            raise DatabaseException(f"Ollama request failed: {str(e)}") from e

    async def _query_openai(self, provider: LLMProvider, question: str, context: str) -> str:
        """调用 OpenAI 模型"""
        try:
            url = "https://api.openai.com/v1/chat/completions"
            headers = {
                "Authorization": f"Bearer {provider.api_key}",
                "Content-Type": "application/json"
            }

            messages = [
                {
                    "role": "system",
                    "content": f"基于以下上下文回答问题：\n{context}"
                },
                {
                    "role": "user",
                    "content": question
                }
            ]

            payload = {
                "model": provider.model_name,
                "messages": messages,
                "temperature": 0.7
            }

            response = requests.post(url, headers=headers, json=payload, timeout=30)
            response.raise_for_status()
            data = response.json()
            return data['choices'][0]['message']['content']
        except requests.RequestException as e:
            logger.error(f"OpenAI query error: {str(e)}")
            raise DatabaseException(f"OpenAI request failed: {str(e)}") from e

    async def _query_siliconflow(self, provider: LLMProvider, question: str, context: str) -> str:
        """调用 SiliconFlow 模型"""
        try:
            url = "https://api.siliconflow.com/v1/completions"
            headers = {
                "Authorization": f"Bearer {provider.api_key}",
                "Content-Type": "application/json"
            }

            prompt = f"""上下文：{context}

            问题：{question}
            
            答案：
            """

            payload = {
                "model": provider.model_name,
                "prompt": prompt,
                "max_tokens": 500
            }

            response = requests.post(url, headers=headers, json=payload, timeout=30)
            response.raise_for_status()
            data = response.json()
            return data['choices'][0]['text']
        except requests.RequestException as e:
            logger.error(f"Siliconflow query error: {str(e)}")
            raise DatabaseException(f"SiliconFlow request failed: {str(e)}") from e
