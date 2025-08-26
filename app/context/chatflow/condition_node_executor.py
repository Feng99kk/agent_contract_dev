from app.context.chatflow.node_executor import NodeExecutor
import logging

logger = logging.getLogger(__name__)

class ConditionNodeExecutor(NodeExecutor):
    """条件节点执行器（支持多分支规则）"""

    async def execute(self, node):
        node_id = node['id']
        branch_rules = node['data'].get('branch_rules', [])
        default_target = node['data'].get('default_target')

        logger.info(f"🔀 执行条件节点: {node.get('label', '')} (ID: {node_id})，共 {len(branch_rules)} 个分支规则")
        logger.info(f"branch_rules: {branch_rules}")
        # 评估所有分支规则
        matched_targets = []
        for rule in branch_rules:
            condition = rule['condition']
            target = rule['target']
            try:
                # 创建安全的评估环境
                safe_env = {
                    'data': self.context.data,
                    'get': self.context.get_data,
                    'predecessors': self.context.predecessor_outputs
                }
                logger.info(f"safe_env: {safe_env}")
                # 评估条件表达式
                result = eval(condition, {}, safe_env)
                if result:
                    matched_targets.append(target)
                    logger.info(f"✅ 分支规则匹配: {condition} → 目标节点 {target}")
            except Exception as e:
                logger.warning(f"⚠️ 分支规则评估失败: {condition} → {str(e)}")

        # 确定最终目标节点
        final_target = matched_targets[0] if matched_targets else default_target

        if not final_target:
            logger.error("❌ 无匹配分支且未设置默认目标")
            raise ValueError("条件节点无匹配分支且未设置默认目标")

        # 保存条件评估结果到上下文
        self.context.add_data(f'condition_{node_id}_target', final_target)
        self.context.current_step += 1

        return {
            "status": "success",
            "matched_branches": matched_targets,
            "final_target": final_target
        }