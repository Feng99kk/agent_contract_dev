import os
import json
import uuid
import logging
from typing import Optional, Dict, List, Any
import requests
from dotenv import load_dotenv
from app.utils.redis_session_store import RedisSessionStore

# 加载环境变量
load_dotenv()
logger = logging.getLogger(__name__)

redis_store = RedisSessionStore()
API_BASE_URL = os.getenv('API_HOST') # Ragflow 服务地址
API_KEY = os.getenv('API_KEY')       # Ragflow api_key
SESSION_NAME = os.getenv('SESSION_NAME', '智能分析')  # 自定义会话名称
CHAT_ID = os.getenv('CHAT_ID')
USER_NAME = os.getenv('USER_NAME', 'sanli')
def create_or_get_session(chat_id):
    """
    创建或获取会话(session)
    
    参数:
        chat_id (str): 聊天会话ID
    
    返回:
        str: 新创建的或现有的 session_id
    """
    # 配置 API 参数
   
    url = f"{API_BASE_URL}/api/v1/chats/{chat_id}/sessions"
    headers = {
        "Authorization": f"Bearer {API_KEY}",
        "Content-Type": "application/json"
    }
    payload = {"name": SESSION_NAME}  # 更改变量名为payload以明确含义
    
    try:
        # 创建新会话 - 使用json参数而不是data
        response = requests.post(url, headers=headers, json=payload, timeout=10)
        response.raise_for_status()  # 检查HTTP状态码
        
        result = response.json()
        logger.info(f"创建会话响应:{result}")
        
        # 检查服务端返回的code字段
        if result.get("code") != 0:
            logger.info(f"服务端返回错误: [代码 {result.get('code')}] {result.get('message')}")
            return None
        
        # 检查session_id是否在响应中
        if "id" in result.get("data", {}):
            session_id = result["data"]["id"]
            logger.info(f"创建新会话成功: {session_id}")
            return session_id
        else:
            logger.error("错误：响应中未找到 session_id")
            return None
            
    except requests.exceptions.RequestException as e:
        logger.error(f"创建会话失败: {str(e)}")
        if hasattr(e, 'response') and e.response:
            logger.error(f"响应状态: {e.response.status_code}, 内容: {e.response.text[:200]}")
        return None


def ragflow_knowledge_qa(chat_id, session_id, question, context=None):
    """
    使用 Ragflow 进行知识问答
    
    参数:
        chat_id (str): 聊天会话ID
        session_id (str): 会话ID
        question (str): 用户问题
        context (dict): 可选上下文
    
    返回:
        dict: 包含答案和相关信息的字典
    """
    url = f"{API_BASE_URL}/api/v1/chats/{chat_id}/completions"
    headers = {
        "Authorization": f"Bearer {API_KEY}",
        "Content-Type": "application/json"
    }
    
    payload = {
        "question": question,
        "session_id": session_id,
        "stream": False
    }
    
    try:
        response = requests.post(url, headers=headers, json=payload, timeout=200)
        # response.raise_for_status()
        result = response.json()
        logger.info(f"result{result}")
        # 解析响应
        answer = result["data"].get("answer", "")
        context = result["data"]["reference"].get("chunks",[])
        sources = result["data"]["reference"].get("doc_aggs", [])
        
        logger.info(f"问答成功! 会话ID: {session_id}")
        logger.info(f"问题: {question}")
        logger.info(f"答案: {answer}{'...' if len(answer) > 200 else ''}")
        logger.info(f"文档: {sources[:200]}{'...' if len(sources) > 200 else ''}")
        if sources:
            logger.info("\n来源文档:")
            for i, source in enumerate(sources[:3], 1):  # 最多显示3个来源
                logger.info(f"{i}. [{source.get('source', '未知')}] {source.get('content', '')[:100]}...")
        
        return {
            "answer": answer,
            "context": context,
            "sources": sources,
            "session_id": session_id,
            "full_response": result
        }
        
    except requests.exceptions.RequestException as e:
        logger.error(f"知识问答请求失败: {str(e)}")
        if response:
            logger.error(f"响应状态: {response.status_code}, 内容: {response.text[:200]}")
        return None
def ragflow_chat(questions):
    # logger.info(f"request param:{questions}")
    return ragflow_chat_workflow(CHAT_ID,questions)

def ragflow_chat_workflow(chat_id, questions):
    """
    完整的 Ragflow 聊天工作流
    
    参数:
        chat_id (str): 聊天会话ID
        questions (list): 要询问的问题列表
    """

    # 1. 创建或获取会话
    session_id = redis_store.get_user_sessions(USER_NAME)
    logger.info(f"session_id from cache:{session_id}")

    if not session_id:
        session_id = create_or_get_session(chat_id)
        redis_store.save_session(USER_NAME,session_id)
    else:
        is_valid = is_session_valid(session_id)
        logger.info(f"test whether the session_id is valid:{is_valid}:{not is_valid}")
        if not is_valid:
            session_id = create_or_get_session(chat_id)
            redis_store.save_session(USER_NAME,session_id)
    
    # if not session_id:
    #     print("无法创建或获取会话，终止流程")
    #     return

    # 2. 使用会话进行知识问答
    context = {}  # 初始化上下文为字典
    
    for i, question in enumerate(questions, 1):
        logger.info(f"\n===== 问题 {i}/{len(questions)} =====")
        result = ragflow_knowledge_qa(chat_id, session_id, question, context)
        return result
        if result is not None:
            # 更新上下文用于后续问题
            context = result.get("context", {})
            
            # 保存结果（在实际应用中）
            #save_qa_result(chat_id, session_id, question, result)
        else:
            logger.info(f"问题 '{question}' 回答失败，将跳过此问题")
            context = {}  # 重置上下文
            continue  # 继续下一个问题

def save_qa_result(chat_id, session_id, question, result):
    """保存问答结果（示例函数）"""
    # 在实际应用中，这里可以将结果保存到数据库或文件
    logger.info(f"\n保存问答结果到会话 {session_id}...")
    # 示例：打印摘要信息
    logger.info(f"问题: {question}")
    logger.info(f"答案摘要: {result['answer'][:100]}...")
    # print(f"来源上下文: {result['context']}")
    logger.info(f"来源文档数: {len(result['sources'])}")

def generate_chat_id():
    """生成新的聊天ID"""
    return str(uuid.uuid4()).replace("-", "")

def is_session_valid(session_id: str) -> bool:
    """
    检查 session_id 在 RAGFlow 中是否有效
    
    参数:
        session_id (str): 要验证的会话ID
        
    返回:
        bool: True 表示有效，False 表示无效
    """
    
    if not all([API_BASE_URL, API_KEY, CHAT_ID]):
        raise ValueError("缺少必要的环境变量配置")
    
    url = f"{API_BASE_URL}/api/v1/chats/{CHAT_ID}/completions"
    headers = {
        "Authorization": f"Bearer {API_KEY}",
        "Content-Type": "application/json"
    }
    
    # 发送一个轻量级的测试请求
    payload = {
        "question": "session check",
        "session_id": session_id,
        "stream": False
    }
    
    try:
        response = requests.post(url, headers=headers, json=payload, timeout=30)
        logger.info(f"测试ragflow session_id 是否有效，返回结果：{response}")
        # 检查响应状态码
        if response.status_code != 200:
            return False
            
        result = response.json()
       
        # 检查 RAGFlow 的响应代码
        if result.get("code") == 0:
            return True
            
        # 检查特定的错误消息
        error_message = result.get("message", "").lower()
        if "invalid session" in error_message or "session not found" in error_message:
            return False
            
        return False
        
    except Exception as e:
        logger.error(f"检查session_id error:{str(e)}")
        return False

# 使用示例
if __name__ == "__main__":
    # 创建新聊天或使用现有聊天ID
    # new_chat_id = generate_chat_id()
    # existing_chat_id = "1a528cb0622f11f08e0cde84137dee27"  # 替换为您的聊天ID
    # existing_chat_id =   # 替换为您的聊天ID
    params = [ { "故障码": "LB06", "故障原因": "Label NG", "发生次数": 54184 }, { "故障码": "LB05", "故障原因": "Label NG", "发生次数": 23969 }, { "故障码": "H003", "故障原因": "NTF Issue", "发生次数": 19655 }, { "故障码": "B36R", "故障原因": "REMOVE TO SFG", "发生次数": 6359 }, { "故障码": "LB04", "故障原因": "Label NG", "发生次数": 4296 }, { "故障码": "B000", "故障原因": "Material issue", "发生次数": 3803 }, { "故障码": "RPLD", "故障原因": "Replace PALADIN", "发生次数": 3509 }, { "故障码": "C009", "故障原因": "Misalignment componennt", "发生次数": 3176 }, { "故障码": "C010", "故障原因": "Dirty part", "发生次数": 2673 }, { "故障码": "LB03", "故障原因": "Label NG", "发生次数": 2358 } ]
    params_str = json.dumps(params, ensure_ascii=False, indent=4)
    query = f"{params_str} 用数据分析专家的角色进行分析，并给出总结及建议"
    # 要询问的问题列表
    questions = [
        query
    ]
    
    # 执行完整工作流
    result = ragflow_chat(questions)
    logger.info(f"分析结果:{result}")
    # chat_with_ragflow(existing_chat_id,query)
