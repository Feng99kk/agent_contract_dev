import json
import logging
from app.context.agent.strategy.ai_agent_strategy import AIAgentStrategy
from app.api.chat_flow_proxy_api import ChatFlowProxyApi
logger = logging.getLogger(__name__)

class ReportGeneratorStrategy(AIAgentStrategy):
    """报告生成策略"""
    def execute(self, params):
        logger.info("执行报告生成策略...")
        predecessors_data = params.get('predecessors_data', {})
        echarts_type = params.get('echarts_type','')
        # prompt = params.get('prompt','')
        pre_params = self.build_params(predecessors_data)
        pre_params_json = json.dumps(pre_params, ensure_ascii=False, indent=2)
        # new_params = f"{pre_params_json} {prompt} {echarts_type}"
        new_params = {
            "workflow_name" : "echarts_sample",
            "prompt" : pre_params_json,
            "chart_type" : echarts_type
        }
        logger.info(f"build the new params:{new_params}")
        chat_flow_proxy_api = ChatFlowProxyApi()
        task_id = params.get('task_id')
        show_think = params.get('show_think')
        if show_think:
            return chat_flow_proxy_api.call_chat_flow_api(new_params,task_id)
        else:
            return chat_flow_proxy_api.call_chat_flow_api(new_params)
    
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