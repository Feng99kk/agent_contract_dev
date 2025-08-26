from app.context.chatflow.node_executor import NodeExecutor
import json
import logging
import inspect
from datetime import datetime
from typing import get_type_hints, Union, List, Dict, Any

logger = logging.getLogger(__name__)


# ------------------------------
# 类型验证工具函数
# ------------------------------
def validate_parameter_type(param_name: str, value: Any, expected_type: type) -> bool:
    """验证参数值是否符合预期类型"""
    if expected_type is Any:
        return True

    # 处理Union类型
    if hasattr(expected_type, '__origin__') and expected_type.__origin__ is Union:
        return any(isinstance(value, t) for t in expected_type.__args__)

    # 处理基本类型和容器类型
    return isinstance(value, expected_type)


def convert_to_type(value: Any, target_type: type) -> Any:
    """将值转换为目标类型"""
    if value is None or target_type is Any:
        return value

    try:
        # 处理列表类型
        if target_type == list and not isinstance(value, list):
            return [value]

        # 处理基本类型转换
        return target_type(value)
    except (ValueError, TypeError):
        return value

class CodeNodeExecutor(NodeExecutor):
    """代码节点执行器（修复参数类型问题）"""

    def __init__(self, context, predecessor_ids=None, **kwargs):
        super().__init__(context)
        self.predecessor_ids = predecessor_ids or []

    async def execute(self, node):
        node_id = node['id']
        title = node['data'].get('title', '未命名代码节点')
        code = node['data'].get('code', '')
        parameters = node['data'].get('parameters', [])
        parameter_mappings = node['data'].get('parameter_mappings', {})
        output_key = node['data'].get('output_key', f'code_output_{node_id}')

        logger.info(f"before code:\r\n{code},output_key:{output_key}")
        # 添加：将压缩的代码恢复为可执行格式
        # code = self.restore_code_format(code)
        # logger.info(f"after code:{code}")
        logger.info(f"💻 执行代码节点: {title} (ID: {node_id})")

        # 准备函数参数（支持字典和字符串类型）
        args = {}
        for param in parameters:
            param_name = param['name']
            if param_name in parameter_mappings:
                mapping_key = parameter_mappings[param_name]
                param_value = self.context.get_data(mapping_key, "")

                # 增强：自动提取代理节点的result字段
                if isinstance(param_value, dict) and 'result' in param_value:
                    logger.info(f"🔍 从字典中提取result字段，: {param_value}")
                    param_value = param_value.get('result', '')

                args[param_name] = param_value

                logger.info(f"📥 参数 {param_name} 映射到 {mapping_key}: {str(args[param_name])[:50]}...")
                logger.info(f"代码块args:{args}")
        # 执行代码
        try:
            local_vars = {}
            exec(code, globals(), local_vars)
            main_func = local_vars.get('main')

            if main_func and callable(main_func):
                result = main_func(**args)
                # 将结果存入上下文
                self.context.add_data(output_key, result)
                self.context.set_predecessor_output(node_id, result)
                logger.info(f"✅ 代码节点 {node_id} 执行成功，输出键: {output_key},{result}")
            else:
                raise Exception("代码中未定义可调用的main函数")

        except Exception as e:
            error_msg = f"代码节点执行失败: {str(e)}"
            logger.error(error_msg)
            self.context.set_predecessor_output(node_id, {"status": "error", "message": error_msg})
            raise

        self.context.current_step += 1
        return {"status": "success", "output_key": output_key, "result": result}

    def restore_code_format(self, compressed_code):
        """将压缩的代码恢复为可执行格式"""
        # 添加必要的换行符
        restored = compressed_code.replace("    ", "\n    ")
        # 确保函数定义后有换行
        restored = restored.replace("):", "):\n")
        return restored
