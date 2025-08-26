from app.context.agent.strategy.ai_agent_strategy import AIAgentStrategy
from app.api.vanna_proxy_api import VannaProxyApi,SQLRequest
import logging
import json
from decimal import Decimal
from pandas import Timestamp
import datetime
import re

logger = logging.getLogger(__name__)

class Text2SqlStrategy(AIAgentStrategy):  
    """  
    图像生成策略类。  
    """  
    def execute(self, params):
        # 假设data包含图像生成所需的输入  
        logger.info("Executing Text2SQL Agent Workflow...")  
        logger.info(f"param:{params}")
        db_config = params.get("db_config",{})
        question = self.extract_db_content(params,db_config.get("db_type"))
        logger.info(f"过滤问题question:{question}")
        request = SQLRequest(question=question,db_config=db_config)
        result = VannaProxyApi.execute_sql(request)
        # 转换为 JSON 字符串（保留原始字符串形式）
        json_str_preserve = json.dumps(result, cls=CustomEncoder, ensure_ascii=False, indent=0)
        return json_str_preserve
        # return generated_image  

    def extract_db_content(self,params, db_type):
        """
        从result中提取指定数据库类型的内容，兼容JSON和文本格式

        参数:
            result: 可能是JSON字符串或普通文本
            db_type: 数据库类型，可选'mysql'或'postgres'

        返回:
            提取到的内容字符串，未找到则返回None
        """
        # 1. 正确获取result（result在predecessors_data中，而非params顶层）
        result = None
        predecessors_data = params.get('predecessors_data', {})
        # 遍历predecessors_data的值，找到包含result的记录（兼容动态键名）
        logger.info(f"当前数据库配置:{db_type}")
        for data in predecessors_data.values():
            if 'result' in data:
                result = data['result']
                break  # 找到第一个result即停止

        logger.info(f"提取到的原始result: {result}")
        # 2. 如果有result，优先处理result
        if result is not None:
            # 尝试按JSON格式处理
            # 去除可能的前后空白
            # 用正则匹配最外层{}或[]之间的内容（简单场景）
            match = re.search(r'\{[\s\S]*\}|\[[\s\S]*\]', result)
            if match:
                json_str = match.group(0)
                try:
                    data = json.loads(json_str)
                    # 处理列表类型数据
                    if isinstance(data, list):
                        for item in data:
                            if isinstance(item, dict) and db_type in item:
                                extracted = item[db_type]
                                logger.info(f"成功提取{db_type}内容: {extracted}")
                                return extracted

                    # 处理字典类型数据
                    elif isinstance(data, dict) and db_type in data:
                        extracted = data[db_type]
                        logger.info(f"成功提取{db_type}内容: {extracted}")
                        return extracted
                    logger.info(f"提取并解析成功:{data}")
                except json.JSONDecodeError:
                    logger.info("提取后内容仍非有效JSON")
                    pass

        # 3. 如果没有result或提取失败，返回处理后的prompt
        prompt = params.get('prompt', '')
        logger.info(f"未从result中提取到内容，使用prompt: {prompt}")
        return prompt.strip()

# 如果需要完全保留原始字符串形式（如 '49909.00'）
# 自定义JSON编码器，处理Decimal和Timestamp类型
class CustomEncoder(json.JSONEncoder):
    def default(self, obj):
        # 处理Decimal类型，转换为字符串以保持精度
        if isinstance(obj, Decimal):
            return str(obj)
        # 处理Timestamp类型，转换为ISO格式字符串
        elif isinstance(obj, Timestamp):
            return obj.isoformat()
        elif isinstance(obj, datetime.date):
            return obj.isoformat()  # 转为ISO格式字符串，如"2019-01-20"
        # 其他类型使用默认处理
        return super(CustomEncoder, self).default(obj)


