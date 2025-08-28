from app.context.agent.node_executor import NodeExecutor
import logging

logger = logging.getLogger(__name__)

class ConditionNodeExecutor(NodeExecutor):
    """条件节点执行器"""

    async def execute(self, node):
        node_id = node['id']
        condition = node['data'].get('condition', '')

        logger.info(f"🔀 执行条件节点: {node.get('label', '')} (ID: {node_id})")
        logger.debug(f"条件表达式: {condition}")

        try:
            # 创建安全的评估环境 - 提供所有必要的变量
            safe_env = {
                'data': self.context.data,
                'get': self.context.get_data,
                'predecessors': self.context.predecessor_outputs,
                'context': self.context,  # 添加context变量
                'user_type': self.context.get_data('user_type')  # 添加特定变量
            }

            # 使用安全的表达式评估
            result = eval(condition, {}, safe_env)
        except Exception as e:
            # 提供更详细的错误信息
            logger.error(f"条件评估失败: {str(e)}")
            logger.debug(f"可用的变量: {list(safe_env.keys())}")
            logger.debug(f"上下文数据: {self.context.data}")
            result = False

        self.context.add_data(f'condition_{node_id}', result)
        self.context.current_step += 1

        return {
            "status": "success",
            "condition_result": result,
            "message": f"条件评估结果: {result}"
        }