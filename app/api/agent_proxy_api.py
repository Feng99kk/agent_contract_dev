
# Create your views here.
import requests
import re
import json
import logging
import os
from dotenv import load_dotenv

# 加载 .env 环境变量
load_dotenv()

logger = logging.getLogger(__name__)

# 从环境变量获取配置
API_HOST = os.getenv("API_HOST")
API_KEY = os.getenv("API_KEY")
AGENT_ID = os.getenv("AGENT_ID")

def runT2SAgent(param):
    # query = data["prompt"]
    query = _buildNewParam(param)
    # logger.info(f"query params is:{query}")
    result_list = _send_request_kb(query)    
    return result_list

def _request_agent_api(api_host,api_key,agent_id,query):
    url = f"{api_host}/api/v1/agents/{agent_id}/sessions"
    headers = {"Authorization": f"Bearer {api_key}"}
    logger.info(f"url:{url}")
    response = requests.post(url, headers=headers)
    logger.info(f"request ragflow text2sql:{response.json()}")
    session_id = response.json()["data"]["id"]
    logger.info(f"session_id:{session_id}")
    url = f"{api_host}/api/v1/agents/{agent_id}/completions"
    data = {
        "id": agent_id,
        "question": query,
        "session_id": session_id,
        "stream": False  # 关闭流式输出
    }
    response = requests.post(url, json=data, headers=headers)
    result = response.json()
    logger.info("查询agent返回结果：\r\n")
    logger.info(result['data'])
    queryTxt = result['data']['answer']
    logger.info(f"query sql={queryTxt}")
    return queryTxt

def _buildNewParam(query):
    new_params = query +",数量倒序,以JSON格式输出,如[{'数量':12,'故障原因':xx}]"
    # new_params = query +",数量倒序"
    logger.info(f"query param is:{new_params}")
    return new_params

def _extract_list_from_string(input_string):
    """
    从字符串中提取列表数据（[{}] 格式）
    
    参数:
        input_string (str): 包含列表数据的字符串
        
    返回:
        list: 提取出的列表数据，如果未找到则返回 None
    """
    try:
        # 使用正则表达式查找列表结构
        match = re.search(r'\[(\{.*?\})\]', input_string, re.DOTALL)
        
        if match:
            # 获取匹配的列表字符串
            list_str = match.group(1)
            
            # 尝试解析为 JSON（使用双引号）
            try:
                # 修复单引号问题：将单引号替换为双引号
                fixed_str = list_str.replace("'", '"')
                # 处理 None 值
                fixed_str = fixed_str.replace('None', 'null')
                # 处理最后一个逗号问题（如果有）
                fixed_str = re.sub(r',\s*\]', ']', fixed_str)
                fixed_str = re.sub(r',\s*$', '', fixed_str)
                
                return json.loads(f'[{fixed_str}]')
            except json.JSONDecodeError as e:
                # 如果 JSON 解析失败，尝试使用 ast.literal_eval
                try:
                    import ast
                    # 修复最后一个元素为 None 的情况
                    fixed_str = list_str.replace('None', 'None')
                    return ast.literal_eval(f'[{fixed_str}]')
                except Exception:
                    logger.error(f"解析失败: {e}")
                    return None
        return None
    except Exception as e:
        logger.error(f"处理过程中出错: {e}")
        return None
def _convert_to_json(table_data):
        # 提取故障原因和数量
    lines = table_data.strip().split('\n')
    # 跳过表头和分隔行 (前两行)
    data_lines = lines[2:]
    
    result = []
    for line in data_lines:
        # 使用 | 分割并过滤空元素
        parts = [p.strip() for p in line.split('|') if p.strip()]
        if len(parts) >= 2:
            fault_reason = parts[0]
            count = int(parts[1])
            result.append({
                "fault_reason": fault_reason,
                "count": count
            })
    
    return result    
def _send_request(question):
#    params = self.buildNewParam(question)
#    print(params)
    result = _request_agent_api(API_HOST,API_KEY,AGENT_ID,question)
    # 提取列表数
    result_list = _convert_to_json(result)     
    # logger.info(result_list)
    return result_list

def _send_request_kb(question):
    result = _request_agent_api(API_HOST,API_KEY,AGENT_ID,question)
    logger.info(f"from text2sql response=\r\n{result}")
    return result
    # agent_id = "1a528cb0622f11f08e0cde84137dee27"
    # result = _request_agent_api(API_HOST,API_KEY,agent_id,result)
    # print("from kb response=\r\n",result)
    
