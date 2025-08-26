
from enum import Enum

class WebEnum(Enum):
    # HTTP状态码，但注意这不是响应体中的'status'字段
    STATUS_CODE = 200
    DB_CONNECT_ERROR_CODE = 400
    WORKFLOW_ID_MISSING = 410
    COLLECTION_NAME_MISSING = 411
    TRAINING_FILES_ID_MISSING = 420
    CONTENT_TYPE = "application/json"
