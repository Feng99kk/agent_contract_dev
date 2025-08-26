import logging
import re
from datetime import datetime
from app.context.chatflow.node_executor import NodeExecutor

logger = logging.getLogger(__name__)

class EndNodeExecutor(NodeExecutor):
    """结束节点执行器"""

    async def execute(self, node):
        """结束节点执行器"""
        logger.info(f"🏁 工作流执行完成: {node.get('label', '')}")

        # 计算总耗时
        start_time = datetime.fromisoformat(self.context.get_data('workflow_start'))
        elapsed = datetime.now() - start_time
        result = node['data'].get('result')
        # logger.info(f"输出结果参数设置：{result},{result is not None}")
        logger.info(f"结果节点:\r\nnode:{node}\r\n{self.context.get_all_predecessors()}")
        if result is not None:
            name_key,new_value = self.replace_placeholder(result)
            final_result = {'result':new_value}
        else:
            # 新增：获取最终结果并添加到返回值
            final_result = {
                "output1": self.context.get_data("output1"),
                "output2": self.context.get_data("output2"),
                "output3": self.context.get_data("output3")
            }

        result = {
            "status": "completed",
            "message": "工作流执行完成",
            "total_steps": self.context.current_step,
            "execution_id": self.context.execution_id,
            "duration_seconds": elapsed.total_seconds(),
            "final_result": final_result
        }

        return result

    def replace_placeholder(self,content: str) -> tuple:
        """
        提取内容中任意位置的${xxx}占位符（如${result}、${output}）并替换为新值

        参数:
            content: 可能包含占位符的文本内容
            new_value: 用于替换占位符的新值

        返回:
            tuple: (原始占位符名称, 替换后的内容)
                   例如: ("result", "替换后的内容")
                   如果未找到占位符，返回 (None, content)
        """
        # 正则模式：匹配任意${xxx}格式的占位符，支持字母、数字和下划线
        pattern = r'\$\{(\w+)\}'

        # 查找第一个匹配的占位符
        match = re.search(pattern, content)

        if not match:
            return (None, content)

        # 提取占位符名称（如"result"、"output"）
        placeholder_name = match.group(1)
        new_value = self.context.get_data(placeholder_name)
        logger.info(f"new_value: {new_value}")
        # 执行替换（只替换第一个匹配项）
        new_content = re.sub(pattern, new_value, content, count=1)

        return (placeholder_name, new_content)