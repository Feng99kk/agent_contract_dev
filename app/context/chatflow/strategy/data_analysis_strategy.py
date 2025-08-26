from app.context.chatflow.strategy.base_strategy import BaseStrategy
from app.api.chat_box_api import ChatBoxApi
import logging

logger = logging.getLogger(__name__)
class DataAnalysisStrategy(BaseStrategy):
    """数据分析策略模拟"""

    def execute(self, params):
        logger.info(f"params: {params}")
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
        # analysis_query = analysis_query.replace('\n','').replace('[','').replace(']','').strip()
        # logger.info(f"处理后的新参数:{analysis_query}")
        # 实际的数据分析逻辑
        # return ChatApi.ragflow_chat(analysis_query)
        chat_box_api = ChatBoxApi()
        return chat_box_api.query_chat_box(wrap_param)

    def get_analysis_config(self,params):
        analysis_config = params.get('analysis_config',{})
        if analysis_config:
             prompt_setting = analysis_config.get('prompt_setting', '')
             provider_text_id = analysis_config.get('provider_text_id')
             return prompt_setting,provider_text_id