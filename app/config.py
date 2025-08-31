import os
from dotenv import load_dotenv
from typing import Optional
# 加载.env文件
load_dotenv()

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
class Settings:
    # Ollama配置
    OLLAMA_BASE_URL: str = os.getenv("OLLAMA_BASE_URL", "http://10.10.10.16:11434")
    LLM_MODEL: str = os.getenv("LLM_MODEL", "qwen3:0.6b")
    EMBEDDING_MODEL: str = os.getenv("EMBEDDING_MODEL", "bge-m3:latest")
    
    # PostgreSQL配置
    DB_HOST: str = os.getenv("DB_HOST", "10.10.10.18")
    DB_PORT: int = int(os.getenv("DB_PORT", "45432"))
    DB_NAME: str = os.getenv("DB_NAME", "bsk_dw")
    DB_USER: str = os.getenv("DB_USER", "PGRoot")
    DB_PASSWORD: str = os.getenv("DB_PASSWORD", "Admin_202505")
    
    # API配置
    API_HOST: str = os.getenv("API_HOST", "0.0.0.0")
    API_PORT: int = int(os.getenv("API_PORT", "8000"))
    API_KEY: Optional[str] = os.getenv("API_KEY")
    
    # 训练配置
    TRAIN_ON_STARTUP: bool = os.getenv("TRAIN_ON_STARTUP", "True").lower() == "true"
    TRAIN_DDL_DIR: str = os.getenv("TRAIN_DDL_DIR", "./training/ddl")
    TRAIN_DOCUMENTS_DIR: str = os.getenv("TRAIN_DOCUMENTS_DIR", "./training/documents")
    TRAIN_SQL_PAIRS_DIR: str = os.getenv("TRAIN_SQL_PAIRS_DIR", "./training/sql_pairs")

    # mongodb
    MONGO_DB_HOST: str = os.getenv("MONGO_DB_HOST","")
    MONGO_DB_PORT: int = os.getenv("MONGO_DB_PORT")
    MONGO_DB_NAME: str = os.getenv("MONGO_DB_NAME","")
    MONGO_DB_USER: str = os.getenv("MONGO_DB_USER","")
    MONGO_DB_PASSWORD: str = os.getenv("MONGO_DB_PASSWORD","")
    MONGO_URI: str = os.getenv("MONGO_URI", "")

    # MinIO配置
    MINIO_ENDPOINT: str = os.getenv("MINIO_ENDPOINT", "localhost:9000")
    MINIO_ACCESS_KEY: str = os.getenv("MINIO_ACCESS_KEY", "minioadmin")
    MINIO_SECRET_KEY: str = os.getenv("MINIO_SECRET_KEY", "minioadmin")
    MINIO_BUCKET: str = os.getenv("MINIO_BUCKET", "vanna-training-data")
    MINIO_SECURE: bool = os.getenv("MINIO_SECURE", "False").lower() == "true"

    KB_BUCKET_NAME: str = os.getenv("KB_BUCKET_NAME", "")

    REDIS_URL = os.getenv("REDIS_URL", "redis://10.10.10.18:16379/0")
    REDIS_HOST = os.getenv("REDIS_HOST", "10.10.10.18")
    REDIS_PORT = os.getenv("REDIS_URL", 16379)
    REDIS_MAX_CONNECTIONS: int = int(os.getenv("REDIS_MAX_CONNECTIONS",10000))
    REDIS_SOCKET_TIMEOUT: int = int(os.getenv("REDIS_SOCKET_TIMEOUT",30))
    REDIS_SOCKET_CONNECT_TIMEOUT: int = int(os.getenv("REDIS_SOCKET_CONNECT_TIMEOUT",5))

    TASK_TIMEOUT = int(os.getenv("TASK_TIMEOUT", 300))  # 5分钟默认超时

    # 文件上传
    MEDIA_URL = '/media/'
    MEDIA_ROOT = os.path.join(BASE_DIR, 'media')
    FILE_UPLOAD_MAX_MEMORY_SIZE = 50 * 1024 * 1024  # 50MB
    DATA_UPLOAD_MAX_MEMORY_SIZE = 50 * 1024 * 1024  # 50MB


# 创建配置实例
settings = Settings()

