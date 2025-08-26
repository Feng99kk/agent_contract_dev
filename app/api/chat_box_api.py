from app.models import LLMProvider
from app.models import KnowledgeFile
from app.schemas.common import ApiResponse
from app.utils.embedding import VectorService
from bson.objectid import ObjectId
import requests
import logging

logger = logging.getLogger(__name__)


class ChatBoxApi:
    """RAG查询服务类，封装向量检索和LLM调用等功能"""

    def query_rag(self, data: dict) :
        """
        执行RAG查询流程：生成问题向量 -> 搜索相似片段 -> 构建上下文 -> 调用LLM生成回答
        """
        logger.info("调用方法: query_rag")
        try:
            # 提取参数
            question = data.get('question')
            file_id = data.get('file_id')
            top_k = data.get('top_k')
            max_distance = data.get('max_distance', 1.2)
            provider_text_id = data.get('provider_text_id')
            provider_embedding_id = data.get('provider_embedding_id')

            # 参数验证
            if not question or not top_k:
                return ApiResponse(status=400, message="缺少必要参数: question 或 top_k")

            # 获取嵌入模型和向量集合名称
            embedding_provider = self._get_embedding_provider(provider_embedding_id)
            collection_name = self._get_collection_name(file_id)

            # 初始化向量服务
            vector_service = VectorService(collection_name, embedding_provider)

            # 生成问题嵌入向量并验证
            question_embedding = vector_service.get_embedding(question)
            if not self._validate_embedding(question_embedding):
                return ApiResponse(status=500, message="问题嵌入向量生成失败或格式无效")

            # 向量搜索获取相似片段
            context_chunks = vector_service.search_similar(
                question_embedding,
                top_k=top_k,
                file_id=file_id,
                max_distance=max_distance
            )
            logger.info(f"找到的相似片段: {context_chunks}")

            # 构建上下文文本
            context_text = "\n\n".join([chunk['text'] for chunk in context_chunks])
            logger.info(f"构建的上下文: {context_text}")

            # 调用LLM生成回答
            response_text = self._query_chat_box(provider_text_id, question, context_text)
            # return ApiResponse(status=200, message="success", data=response)
            return response_text
        except Exception as e:
            logger.error(f"RAG查询错误: {str(e)}", exc_info=True)
            return ''

    def query_chat_box(self, data: dict) :
        """直接调用LLM生成回答（不使用RAG上下文）"""
        try:
            provider_text_id = data.get('provider_text_id')
            question = data.get('question')

            if not question:
                return ApiResponse(status=400, message="缺少必要参数: question")

            logger.info(f"进入分析的参数：provider_text_id:{provider_text_id}, question:{question}")
            response_text = self._query_chat_box(provider_text_id, question, '')
            return response_text
        except Exception as e:
            logger.error(f"聊天框查询错误: {str(e)}", exc_info=True)
            return ''

    def _query_chat_box(self, provider_text_id: str, question: str, context_text: str) -> str:
        """根据提供商类型调用相应的LLM接口"""
        # 获取LLM提供商配置
        provider = self._get_llm_provider(provider_text_id)
        if not provider:
            raise ValueError("未配置有效的LLM提供商")

        # 根据提供商类型调用不同的接口
        if provider.provider_type == 'OLLAMA':
            return self._query_ollama(provider, question, context_text)
        elif provider.provider_type == 'OPENAI':
            return self._query_openai(provider, question, context_text)
        elif provider.provider_type == 'SILICONFLOW':
            return self._query_siliconflow(provider, question, context_text)
        else:
            raise ValueError(f"不支持的提供商类型: {provider.provider_type}")

    def _query_ollama(self, provider: LLMProvider, question: str, context: str) -> str:
        """调用OLLAMA接口生成回答"""
        url = f"{provider.base_url}/api/generate"
        prompt = self._build_prompt(question, context)

        payload = {
            "model": provider.model_name,
            "prompt": prompt,
            "stream": False
        }

        try:
            response = requests.post(url, json=payload, timeout=300)
            response.raise_for_status()
            output = response.json().get('response', '')
            logger.info(f"OLLAMA生成结果: {output}")
            return output
        except requests.RequestException as e:
            logger.error(f"OLLAMA查询错误: {str(e)}", exc_info=True)
            raise

    def _query_openai(self, provider: LLMProvider, question: str, context: str) -> str:
        """调用OpenAI接口生成回答"""
        url = "https://api.openai.com/v1/chat/completions"
        headers = {
            "Authorization": f"Bearer {provider.api_key}",
            "Content-Type": "application/json"
        }

        messages = [
            {
                "role": "system",
                "content": f"你是一个助手，基于以下上下文回答问题：\n{context}"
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

        try:
            response = requests.post(url, headers=headers, json=payload, timeout=30)
            response.raise_for_status()
            data = response.json()
            return data['choices'][0]['message']['content']
        except requests.RequestException as e:
            logger.error(f"OpenAI查询错误: {str(e)}", exc_info=True)
            raise

    def _query_siliconflow(self, provider: LLMProvider, question: str, context: str) -> str:
        """调用硅基流动接口生成回答"""
        url = "https://api.siliconflow.com/v1/completions"
        headers = {
            "Authorization": f"Bearer {provider.api_key}",
            "Content-Type": "application/json"
        }

        prompt = self._build_prompt(question, context)

        payload = {
            "model": provider.model_name,
            "prompt": prompt,
            "max_tokens": 500
        }

        try:
            response = requests.post(url, headers=headers, json=payload, timeout=30)
            response.raise_for_status()
            data = response.json()
            return data['choices'][0]['text']
        except requests.RequestException as e:
            logger.error(f"Siliconflow查询错误: {str(e)}", exc_info=True)
            raise

    def _get_collection_name(self, file_id: str) -> str:
        """获取文件对应的向量集合名称"""
        if file_id:
            kf = KnowledgeFile.objects.get(id=ObjectId(file_id))
            return kf.collection_name
        return ""

    def _get_embedding_provider(self, provider_embedding_id: str) -> LLMProvider:
        """获取嵌入模型提供商"""
        if provider_embedding_id:
            return LLMProvider.objects.get(id=ObjectId(provider_embedding_id))
        return LLMProvider.objects.filter(is_default=True).first()

    def _get_llm_provider(self, provider_text_id: str) -> LLMProvider:
        """获取LLM提供商"""
        if provider_text_id:
            return LLMProvider.objects.get(id=ObjectId(provider_text_id))
        return LLMProvider.objects.filter(is_default=True).first()

    def _validate_embedding(self, embedding: list) -> bool:
        """验证嵌入向量的格式和长度"""
        if not embedding or not isinstance(embedding, list):
            logger.error(f"嵌入向量格式错误：非列表类型，实际为 {type(embedding)}")
            return False

        if len(embedding) != 1024:
            logger.error(f"嵌入向量长度错误：实际 {len(embedding)}，预期 1024")
            return False

        logger.info(f"嵌入向量有效，长度：{len(embedding)}")
        return True

    def _build_prompt(self, question: str, context: str) -> str:
        """构建提示词模板"""
        if context:
            return f"""基于以下上下文信息：
                    {context}
                    
                    请回答以下问题：
                    {question}
                    """
        return question