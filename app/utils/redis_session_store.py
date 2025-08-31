import os
import json
from redis import Redis
from dotenv import load_dotenv

# 加载环境变量
load_dotenv()

class RedisSessionStore:
    def __init__(self):
        self.redis = Redis(
            host=os.getenv('REDIS_HOST', 'localhost'),
            port=int(os.getenv('REDIS_PORT', 16379)),
            db=int(os.getenv('REDIS_DB', 0)),
            password=os.getenv('REDIS_PASSWORD', None),
            decode_responses=True  # 自动解码为字符串
        )
    
    def save_session(self, user_id: str, session_id: str, metadata: dict = None):
        """
        保存用户会话数据
        :param user_id: 用户唯一标识
        :param session_id: 会话唯一标识
        :param metadata: 额外元数据 (可选)
        """
        print(f"user_id:{user_id},session_id:{session_id}")
        # 存储 session_id -> user_id 的映射
        self.redis.set(f"session:{session_id}", user_id)
        
        # 存储用户所有 session 的集合
        self.redis.set(user_id, session_id)
        
        # 存储会话元数据 (如果存在)
        if metadata:
            self.redis.hset(
                f"session:{session_id}:metadata",
                mapping={k: json.dumps(v) for k, v in metadata.items()}
            )
    
    def get_user_sessions(self, user_id: str) -> list:
        """
        获取用户的所有 session_id
        :param user_id: 用户ID
        :return: session_id 列表
        """
        return self.redis.get(user_id)
    
    def get_session_user(self, session_id: str) -> str:
        """
        根据 session_id 获取关联的 user_id
        :param session_id: 会话ID
        :return: 关联的用户ID
        """
        return self.redis.get(f"session:{session_id}")
    
    def get_session_metadata(self, session_id: str) -> dict:
        """
        获取会话元数据
        :param session_id: 会话ID
        :return: 元数据字典
        """
        return {
            k: json.loads(v) 
            for k, v in self.redis.hgetall(f"session:{session_id}:metadata").items()
        }

# 使用示例
if __name__ == "__main__":
    store = RedisSessionStore()
    
    # 保存会话数据
    store.save_session(
        user_id="user_123",
        session_id="session_abc",
        metadata={
            "created_at": "2023-10-01T12:00:00Z",
            "app_version": "1.2.3",
            "context": "customer_support"
        }
    )
    
    # 查询用户所有会话
    sessions = store.get_user_sessions("user_123")
    print(f"User sessions: {sessions}")
    
    # 查询会话所属用户
    user = store.get_session_user("session_abc")
    print(f"Session belongs to: {user}")
    
    # 获取会话元数据
    metadata = store.get_session_metadata("session_abc")
    print(f"Session metadata: {metadata}")