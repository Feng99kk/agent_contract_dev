from datetime import datetime

from app.context.agent.node_executor import NodeExecutor
import logging

logger = logging.getLogger(__name__)

class EndNodeExecutor(NodeExecutor):
    """结束节点执行器"""

    async def execute(self, node):
        logger.info(f"🏁 工作流执行完成: {node.get('label', '')}")

        # 计算总耗时
        start_time = datetime.fromisoformat(self.context.get_data('workflow_start'))
        elapsed = datetime.now() - start_time

        result = {
            "status": "completed",
            "message": "工作流执行完成",
            "total_steps": self.context.current_step,
            "execution_id": self.context.execution_id,
            "duration_seconds": elapsed.total_seconds(),
            "results": self.context.data
        }

        # logger.info(f"✅ 工作流执行结果: {json.dumps(result, indent=2, ensure_ascii=False)}")
        return result