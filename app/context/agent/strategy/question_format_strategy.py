import asyncio
import logging
import copy
from app.context.agent.strategy.ai_agent_strategy import AIAgentStrategy
from app.api.chat_box_api import ChatBoxApi
from app.utils.data_handler import transfer_data
logger = logging.getLogger(__name__)

class QuestionFormatStrategy(AIAgentStrategy):
    """报告生成策略"""
    def execute(self, params):
        logger.info("正在进行问题分类整理...")
        # predecessors_data = params.get('predecessors_data', {})
        logger.info(f"params:{params}")
        chat_params = self.extract_question(params)
        logger.info(f"chat_params:{chat_params}")
        chat_box_api = ChatBoxApi()
        question_result = chat_box_api.query_rag(chat_params)
        extracted_content,filter_question = transfer_data(question_result)
        task_id = params.get('task_id')
        logger.info(f"task_id:{task_id},extracted_content:{extracted_content}")
        # 同步代码中调度异步函数：用 asyncio.run()
        self.update_task(task_id,extracted_content)

        logger.info(f"filter_question:{filter_question}")
        return filter_question

    def extract_question(self,params):
        chat_config = copy.deepcopy(params.get("chat_config", {}))
        logger.info(f"chat_config:{chat_config}")
        chat_prompt = chat_config.get("chat_prompt")
        logger.info(f"chat_prompt:{chat_prompt}")
        prompt = params.get('prompt')
        logger.info(f"prompt:{prompt}")
        chat_config['question'] = f"{prompt}{chat_prompt}"
        logger.info(f"转换后的chat_config:{chat_config}")
        return chat_config


