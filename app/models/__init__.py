from .workflow_config import WorkflowConfig
from .llm_provider import LLMProvider
from .knowledge_file import KnowledgeFile
from .chunk import Chunk
from .training_file import TrainingFile
from .chat_flow_config import ChatFlowConfig
from app.config import settings

from mongoengine import connect
# connect('tws', host='mongodb://127.0.0.1:27017/tws?authSource=admin&directConnection=true')
connect('tws',host=settings.MONGO_URI)