from app.context.chatflow.strategy.base_strategy import BaseStrategy
from app.api.chat_box_api import ChatBoxApi
from app.utils.data_handler import transfer_data
import logging

logger = logging.getLogger(__name__)
class DataAnalysisStrategy(BaseStrategy):
    """数据分析策略模拟"""

    def execute(self, params):
        logger.info(f"chat flow for DataAnalysisStrategy...params: {params}")
        query = params.get("query")
        prompt_setting, provider_text_id = self.get_analysis_config(params)
        logger.info(f"prompt_setting:{prompt_setting},provider_text_id:{provider_text_id}")
        analysis_result = {
            "message": "数据分析结果",
            "chart_type": params.get("echarts_type"),
            "data": params,
            "custom_params": "result",
            "result": "这是模拟的数据分析输出内容，包含图表标记```echarts和相关数据```"
        }
        logger.info("analysis_result: {}".format(analysis_result))
        wrap_param = {
            "question": f"提供数据：{query},需求目标:{prompt_setting}",
            "provider_text_id": provider_text_id
        }
        chat_box_api = ChatBoxApi()
        response_text = chat_box_api.query_chat_box(wrap_param)
        logger.info(f"找出echarts的response_text:{response_text}")
        extracted_content, filter_question = transfer_data(response_text)
        # 同步代码中调度异步函数：用 asyncio.run()
        self.update_task_status(params, extracted_content)
        return response_text

    def get_analysis_config(self,params):
        analysis_config = params.get('analysis_config',{})
        if analysis_config:
             prompt_setting = analysis_config.get('prompt_setting', '')
             provider_text_id = analysis_config.get('provider_text_id')
             return prompt_setting,provider_text_id