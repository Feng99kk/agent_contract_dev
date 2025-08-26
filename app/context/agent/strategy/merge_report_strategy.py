import logging
from app.context.agent.strategy.ai_agent_strategy import AIAgentStrategy
logger = logging.getLogger(__name__)

class MergeReportStrategy(AIAgentStrategy):
    """报告生成策略"""
    def execute(self, params):
        logger.info("整合报告生成内容...")
        # predecessors_data = params.get('predecessors_data', {})
        # logger.info(f"MergeReportStrategy....params:{params}")
        pre_results = self.extract_answers_by_strategy(params)
        logger.info(f"merge data:{pre_results}")
        return pre_results
        
        # return DifyAgentApi.call_dify_api(predecessors_data)
    def extract_answers_by_strategy(self,data):
        """
        从数据中提取predecessors_data里不同strategy对应的answer，按策略类型分类
        
        参数:
            data: 包含predecessors_data的字典，结构如示例所示
            
        返回:
            字典，key为strategy值（如'data_analysis'、'report_generator'），
            value为对应的answer内容；若未找到则对应key的值为None
        """
        # 初始化结果字典，预设可能的策略类型（可根据实际场景扩展）
        result = {
            'data_analysis': [],
            'report_generator': [],
            'report_type': None,
            'layout_type': None
        }
        
        # 获取predecessors_data，默认空字典避免KeyError
        predecessors_data = data.get('predecessors_data', {})
        layout_type = data.get('layout_type','')
        # 遍历predecessors_data中所有条目（不依赖键名，如5、6）
        for item in predecessors_data.values():
            # 提取当前条目的strategy和result
            strategy = item.get('strategy')
            item_result = item.get('result', {})
            
            # 根据strategy提取对应的answer
            if strategy == 'data_analysis':
                # 截取</think>后面的内容
                # extracted_content, filter_question = transfer_data(item_result)
                # task_id = data.get('task_id')
                # logger.info(f"task_id:{task_id},extracted_content:{extracted_content}")
                # self.update_task(task_id,extracted_content)
                result['data_analysis'].append(item_result)
                result['report_type'] = 'text'
            elif strategy == 'report_generator':
                logger.info(f"item_result: {item_result}")
                result['report_generator'].append(item_result.get('result'))
                result['report_type'] = 'echarts'
        if not layout_type:
            result['layout_type'] = layout_type
        return result

    def extract_content_after_marker(self,text: str, marker: str = '<think>') -> str:
        """
        截取标记后面的内容并过滤前后空格

        参数:
            text: 原始文本（大模型回答结果）
            marker: 分隔标记，默认为 '</think>'

        返回:
            标记后内容（已过滤前后空格），若标记不存在则返回空字符串
        """
        # 查找标记的位置
        marker_index = text.find(marker)

        # 如果未找到标记，返回空字符串
        if marker_index == -1:
            return ""

        # 截取标记后面的内容（从标记结束位置开始）
        content_after = text[marker_index + len(marker):]

        # 过滤前后空格（包括换行符、制表符等空白字符）
        cleaned_content = content_after.strip()

        return cleaned_content