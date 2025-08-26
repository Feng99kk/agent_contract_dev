from app.context.agent.strategy.ai_agent_strategy import AIAgentStrategy
from app.api.chat_box_api import ChatBoxApi
from app.utils.data_handler import transfer_data
import json
import logging

logger = logging.getLogger(__name__)

class DataAnalysisStrategy(AIAgentStrategy):
    """数据分析策略"""
    def execute(self, params):
        logger.info("执行数据分析策略...")
        # 这里可以使用前置节点的输出
        predecessors_data = params.get('predecessors_data', {})
        logger.info(f"参数:{params}")
        prompt_setting, provider_text_id = self.get_analysis_config(params)
        logger.info(f"prompt_setting:{prompt_setting},provider_text_id:{provider_text_id}")
        pre_params = self.build_params(predecessors_data)
        pre_params_json = json.dumps(pre_params, ensure_ascii=False, indent=2)
         # 判断是否为空（包括空字符串、None等情况）
        if not prompt_setting:
            prompt_setting = "请以数据分析专家的角色对以下故障数据进行深入分析，并给出总结及建议:"
        # logger.info(f"prompt_setting:{prompt_setting}")
        # analysis_query = [
        #     f"{prompt_setting},{pre_params_json}"
        # ]
        wrap_param = {
            "question":f"{prompt_setting},{pre_params_json}",
            "provider_text_id":provider_text_id
        }
        # 实际的数据分析逻辑
        chat_box_api = ChatBoxApi()
        analysis_result = chat_box_api.query_chat_box(wrap_param)
        extracted_content, filter_question = transfer_data(analysis_result)
        task_id = params.get('task_id')
        logger.info(f"DataAnalysisStrategy...task_id:{task_id},extracted_content:{extracted_content}")
        # 同步代码中调度异步函数：用 asyncio.run()
        self.update_task(task_id, extracted_content)
        return filter_question
    def build_params(self,predecessors_data):
          # 遍历predecessors_data中的所有值（不依赖键名）
        """
        Extracts the first 'result' value found in the predecessors_data dictionary.
        
        Args:
            predecessors_data (dict): Dictionary containing predecessor data to analyze.
        
        Returns:
            The value of the first encountered 'result' key, or None if not found.
        """
        for item in predecessors_data.values():
            # 检查当前项是否包含'result'键
            if 'result' in item:
                return item['result']
    def get_analysis_config(self,params):
        analysis_config = params.get('analysis_config',{})
        if analysis_config:
             prompt_setting = analysis_config.get('prompt_setting', '')
             provider_text_id = analysis_config.get('provider_text_id')
             return prompt_setting,provider_text_id