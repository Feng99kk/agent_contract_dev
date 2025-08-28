import logging
from datetime import datetime
import asyncio

from app.context.chatflow.strategy.agent_proxy_strategy import AgentProxyStrategy
from app.context.chatflow.start_node_executor import StartNodeExecutor
from app.context.chatflow.condition_node_executor import ConditionNodeExecutor
from app.context.chatflow.agent_node_executor import AgentNodeExecutor
from app.context.chatflow.code_node_executor import CodeNodeExecutor
from app.context.chatflow.end_node_executor import EndNodeExecutor

# 配置日志
logger = logging.getLogger(__name__)

# ------------------------------
# 工作流核心实现
# ------------------------------


# ------------------------------
# 工作流配置 - 修复了代码块语法错误
# ------------------------------
sample_workflow_config = {
    "_id": "parametrized_code_workflow",
    "name": "支持带参数Python函数的工作流",
    "nodes": [
        {
            "id": "start",
            "node_type": "start",
            "position": {"x": 50, "y": 200},
            "data": {"label": "开始"},
            "label": "开始"
        },
        {
            "id": "input_data",
            "node_type": "code",
            "position": {"x": 150, "y": 200},
            "data": {
                "title": "生成客户数据",
                "code": "import random\nfrom typing import Dict\n\n\ndef main():\n    # 生成随机客户数据\n    return {\n        'customer_id': 'CUST-' + str(random.randint(1000, 9999)),\n        'name': '客户' + str(random.randint(1, 100)),\n        'score': random.randint(0, 100),\n        'purchases': random.randint(1, 50),\n        'registered': '2023-05-15'\n    }",
                "output_key": "customer_data"
            },
            "label": "生成客户数据"
        },
        {
            "id": "customer_segment",
            "node_type": "condition",
            "position": {"x": 300, "y": 200},
            "data": {
                "label": "客户细分",
                "branch_rules": [
                    {
                        "condition": "get('customer_data') and get('customer_data')['score'] >= 90",
                        "target": "vip_analysis"
                    },
                    {
                        "condition": "get('customer_data') and get('customer_data')['score'] >= 70 and get('customer_data')['score'] < 90",
                        "target": "high_value_analysis"
                    },
                    {
                        "condition": "get('customer_data') and get('customer_data')['score'] >= 40 and get('customer_data')['score'] < 70",
                        "target": "medium_value_analysis"
                    },
                    {
                        "condition": "get('customer_data') and get('customer_data')['score'] < 40",
                        "target": "low_value_analysis"
                    }
                ],
                "default_target": "low_value_analysis"  # 添加默认分支
            },
            "label": "客户细分"
        },
        {
            "id": "vip_analysis",
            "node_type": "agent",
            "position": {"x": 500, "y": 100},
            "data": {
                "title": "VIP客户分析",
                "strategy": "data_analysis",
                "prompt": "分析VIP客户特征"
            },
            "label": "VIP分析"
        },
        {
            "id": "high_value_analysis",
            "node_type": "agent",
            "position": {"x": 500, "y": 200},
            "data": {
                "title": "高价值客户分析",
                "strategy": "data_analysis",
                "prompt": "分析高价值客户特征"
            },
            "label": "高价值分析"
        },
        {
            "id": "medium_value_analysis",
            "node_type": "agent",
            "position": {"x": 500, "y": 300},
            "data": {
                "title": "中等价值客户分析",
                "strategy": "data_analysis",
                "prompt": "分析中等价值客户特征"
            },
            "label": "中等价值分析"
        },
        {
            "id": "low_value_analysis",
            "node_type": "agent",
            "position": {"x": 500, "y": 400},
            "data": {
                "title": "低价值客户分析",
                "strategy": "data_analysis",
                "prompt": "分析低价值客户特征"
            },
            "label": "低价值分析"
        },
        {
            "id": "calculate_value",
            "node_type": "code",
            "position": {"x": 700, "y": 200},
            "data": {
                "title": "计算客户价值",
                "code": "from typing import Dict\n\n\ndef main(customer: Dict, analysis: Dict) -> Dict:\n    # 计算客户终身价值\n    base_value = customer['score'] * 10\n    purchase_factor = min(customer['purchases'] / 5, 3)\n    trend_factor = 1.5 if analysis['low_value_analysis']['result']['trend'] == 'upward' else 1.0\n    \n    lifetime_value = base_value * purchase_factor * trend_factor\n    \n    return {\n        'customer_id': customer['customer_id'],\n        'base_value': base_value,\n        'purchase_factor': round(purchase_factor, 2),\n        'trend_factor': trend_factor,\n        'lifetime_value': round(lifetime_value, 2),\n        'rating': 'A' if lifetime_value > 1000 else 'B' if lifetime_value > 500 else 'C'\n    }",
                "parameters": [
                    {
                        "name": "customer",
                        "type": "Dict",
                        "required": True,
                        "description": "客户基本信息"
                    },
                    {
                        "name": "analysis",
                        "type": "Dict",
                        "required": True,
                        "description": "客户分析结果"
                    }
                ],
                "parameter_mappings": {
                    "customer": "customer_data",
                    "analysis": "predecessors"  # 使用前置节点数据，适配所有分析分支
                },
                "output_key": "customer_value"
            },
            "label": "计算客户价值"
        },
        {
            "id": "generate_report",
            "node_type": "agent",
            "position": {"x": 900, "y": 200},
            "data": {
                "title": "生成报告摘要",
                "strategy":"report_generator",
                "code": "from typing import Dict\nfrom datetime import datetime\n\n\ndef main(customer: Dict, value: Dict) -> str:\n    # 生成报告摘要\n    return (f\"客户{customer['name']}({customer['customer_id']})的终身价值为{value['lifetime_value']}元，评级为{value['rating']}。\" +\n            f\"计算依据：基础分{customer['score']}，购买因子{value['purchase_factor']}，趋势因子{value['trend_factor']}。\" +\n            f\"生成时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\")",
                "parameters": [
                    {
                        "name": "customer",
                        "type": "Dict",
                        "required": True
                    },
                    {
                        "name": "value",
                        "type": "Dict",
                        "required": True
                    }
                ],
                "parameter_mappings": {
                    "customer": "customer_data",
                    "value": "customer_value"
                },
                "output_key": "report_summary"
            },
            "label": "生成报告摘要"
        },
        {
            "id": "end",
            "node_type": "end",
            "position": {"x": 1100, "y": 200},
            "data": {"label": "结束"},
            "label": "结束"
        }
    ],
    "edges": [
        {"source": "start", "target": "input_data"},
        {"source": "input_data", "target": "customer_segment"},
        # 添加条件节点到各分支节点的连接
        {"source": "customer_segment", "target": "vip_analysis"},
        {"source": "customer_segment", "target": "high_value_analysis"},
        {"source": "customer_segment", "target": "medium_value_analysis"},
        {"source": "customer_segment", "target": "low_value_analysis"},
        # 原有其他连接保持不变
        {"source": "vip_analysis", "target": "calculate_value"},
        {"source": "high_value_analysis", "target": "calculate_value"},
        {"source": "medium_value_analysis", "target": "calculate_value"},
        {"source": "low_value_analysis", "target": "calculate_value"},
        {"source": "calculate_value", "target": "generate_report"},
        {"source": "generate_report", "target": "end"}
    ]
}

class ChatFlowContext:
    """工作流执行上下文，用于在节点间传递数据"""

    def __init__(self):
        self.data = {}  # 存储节点间的共享数据
        self.current_step = 0  # 当前执行步骤
        self.execution_id = datetime.now().strftime("%Y%m%d%H%M%S")  # 唯一执行ID
        self.start_time = datetime.now()
        self.predecessor_outputs = {}  # 存储前置节点的输出

    def add_data(self, key, value):
        """添加数据到上下文"""
        self.data[key] = value

    def get_data(self, key, default=None):
        """从上下文获取数据"""
        return self.data.get(key, default)

    def set_predecessor_output(self, node_id, output):
        """存储前置节点的输出"""
        self.predecessor_outputs[node_id] = output

    def get_predecessor_output(self, node_id):
        """获取前置节点的输出"""
        return self.predecessor_outputs.get(node_id)

    def get_all_predecessors(self):
        """获取所有前置节点的输出"""
        return self.predecessor_outputs


class WorkflowEngine:
    """工作流引擎"""

    def __init__(self, workflow_config, params, initial_data=None):
        self.workflow_config = workflow_config
        self.context = ChatFlowContext()
        self.params = params
        logger.info(f"执行工作流引擎参数: {params}")

        # 添加初始数据到上下文
        if initial_data:
            for key, value in initial_data.items():
                self.context.add_data(key, value)

        # 注册节点类型对应的执行器
        self.executor_registry = {
            "start": StartNodeExecutor,
            "agent": lambda ctx, **kwargs: AgentNodeExecutor(
                ctx,
                AgentProxyStrategy(self.params),** kwargs
            ),
            "condition": ConditionNodeExecutor,
            "code": CodeNodeExecutor,
            "end": EndNodeExecutor
        }

        # 构建节点执行图
        self.build_execution_graph()

    def build_execution_graph(self):
        """构建节点执行图"""
        # 1. 创建节点ID到节点的映射
        logger.info(f"self.workflow_config['nodes']: {self.workflow_config['nodes']}")
        self.nodes = {node['id']: node for node in self.workflow_config['nodes']}
        logger.info(f"self.nodes: {self.nodes}")
        # 2. 创建连接关系映射
        self.outgoing_edges = {}
        self.incoming_edges = {}
        logger.info(f"self.outgoing_edges: {self.workflow_config['edges']}")
        for edge in self.workflow_config['edges']:
            source = edge['source']
            target = edge['target']

            # 处理源节点到目标节点的映射
            logger.info(f"self.outgoing_edges: {self.outgoing_edges}")
            if source not in self.outgoing_edges:
                self.outgoing_edges[source] = []
            self.outgoing_edges[source].append({
                'edge_id': edge['id'],
                'target': target,
                'condition': edge.get('data', {}).get('condition')
            })

            # 处理目标节点到源节点的映射
            if target not in self.incoming_edges:
                self.incoming_edges[target] = []
            self.incoming_edges[target].append(source)

        # 3. 找到开始节点
        self.start_node = next(
            (node for node in self.workflow_config['nodes'] if node['node_type'] == 'start'),
            None
        )

        if not self.start_node:
            raise ValueError("工作流配置中未找到开始节点")

    async def execute_node(self, node,task_id):
        """执行单个节点"""
        node_id = node['id']
        node_type = node['node_type']
        logger.info(f"当前节点:{node_id},节点类型node_type: {node_type}")

        # 确保task_id非空再存入上下文（避免None值）
        if task_id:
            self.context.add_data('task_id', task_id)
            logger.info(f"节点 {node_id} 存入task_id: {task_id}")
        else:
            logger.warning(f"节点 {node_id} 接收的task_id为空，跳过存储")

        # 获取或创建执行器
        executor_class = self.executor_registry.get(node_type)
        if not executor_class:
            logger.error(f"未知节点类型: {node_type}")
            return None

        # 获取当前节点的前置节点ID
        predecessor_ids = self.incoming_edges.get(node_id, [])
        logger.info(f"predecessor_ids: {predecessor_ids}")
        # 创建执行器并传入前置节点ID
        executor = executor_class(
            self.context,
            predecessor_ids=predecessor_ids
        )
        logger.info(f"当前执行器节点: {executor}")
        result = await executor.execute(node)

        # 记录执行结果
        self.context.add_data(f'execution_{node_id}', result)
        return result

    def get_next_nodes(self, current_node, execution_result=None):
        """获取当前节点的下一个节点"""
        node_id = current_node['id']
        next_nodes = []

        # 检查是否有出边
        if node_id in self.outgoing_edges:
            for edge in self.outgoing_edges[node_id]:
                # 处理条件节点的分支选择
                if current_node['node_type'] == 'condition':
                    # 从上下文获取条件节点评估的最终目标
                    final_target = self.context.get_data(f'condition_{node_id}_target')
                    if final_target == edge['target']:
                        next_nodes.append(self.nodes[edge['target']])
                        logger.info(f"📌 条件节点 {node_id} 选择分支: {edge['target']}")
                else:
                    # 非条件节点，直接添加所有出边目标
                    next_nodes.append(self.nodes[edge['target']])

        return next_nodes

    async def execute_workflow(self,task_id=None):
        """执行工作流"""
        if not self.start_node:
            raise RuntimeError("未找到开始节点，无法执行工作流")

        # 使用队列管理待执行节点
        queue = asyncio.Queue()
        await queue.put(self.start_node)
        visited_nodes = set()
        results = []

        # 执行工作流直到所有节点完成
        while not queue.empty():
            current_node = await queue.get()
            node_id = current_node['id']

            # 跳过已访问节点（避免循环）
            if node_id in visited_nodes:
                continue

            visited_nodes.add(node_id)
            logger.info(f"🔄 执行节点: {node_id} ({current_node.get('label', '')})")

            # 执行当前节点
            result = await self.execute_node(current_node,task_id)

            if result:
                results.append({
                    "node_id": node_id,
                    "node_type": current_node['node_type'],
                    "result": result
                })

            # 获取下一个节点并加入队列
            next_nodes = self.get_next_nodes(current_node, result)
            for next_node in next_nodes:
                if next_node['id'] not in visited_nodes:
                    await queue.put(next_node)

        return results




async def run_workflow(workflow_config=None):
    """执行支持带参数Python函数的工作流示例"""
    # 初始化工作流引擎
    engine = WorkflowEngine(
        workflow_config,
        params={"query": "带参数Python函数的工作流测试"},
        initial_data={
            "analysis_date": datetime.now().strftime("%Y-%m-%d"),
            "department": "销售部"
        }
    )

    # 执行工作流
    results = await engine.execute_workflow()

    # 输出执行结果
    logger.info("\n=== 工作流执行结果 ===")
    for res in results:
        logger.info(f"返回result:{res}")
        node_info = f"节点 {res['node_id']} ({res['node_type']})"
        status = res['result']['status']

        if res['node_type'] == 'condition':
            details = f"匹配分支: {res['result']['matched_branches']}"
        elif res['node_type'] == 'agent':
            details = f"处理完成: {res['result']['api_name']}"
        elif res['node_type'] == 'code':
            # 安全获取output_key，避免KeyError
            output_key = res['result'].get('output_key')
            if output_key:
                details = f"输出到: {output_key} → {str(engine.context.get_data(output_key))[:100]}..."
            else:
                details = "代码执行失败"
        else:
            details = res['result'].get('message', '')

        logger.info(f"{node_info}: {status} | {details}")

    # 展示最终报告摘要
    report_summary = engine.context.get_data('report_summary')
    if report_summary:
        logger.info("\n=== 最终报告摘要 ===")
        logger.info(report_summary)


if __name__ == "__main__":
    """运行工作流示例"""
    try:
        asyncio.run(run_workflow(sample_workflow_config))
    except Exception as e:
        logger.error(f"工作流执行失败: {str(e)}", exc_info=True)
