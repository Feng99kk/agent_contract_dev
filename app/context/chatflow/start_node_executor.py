from datetime import datetime
from app.context.chatflow.node_executor import NodeExecutor
import logging

logger = logging.getLogger(__name__)

class StartNodeExecutor(NodeExecutor):
    """开始节点执行器"""

    async def execute(self, node):
        logger.info(f"🏁 开始工作流执行: {node.get('label', '')}")
        self.context.add_data('workflow_start', datetime.now().isoformat())
        self.context.current_step += 1
        return {"status": "success", "message": "工作流已启动"}