
from datetime import datetime

from app.context.agent.agent_node_executor import AgentNodeExecutor
from app.context.agent.condition_node_executor import ConditionNodeExecutor
from app.context.agent.end_node_executor import EndNodeExecutor
from app.context.agent.start_node_executor import StartNodeExecutor
from app.context.agent.strategy.agent_proxy_strategy import AgentProxyStrategy
import asyncio
import json
import logging
import time

logger = logging.getLogger(__name__)


class MultipleAgentContext:
    """工作流执行上下文，用于在节点间传递数据"""

    def __init__(self):
        self.data = {}  # 存储节点间的共享数据
        self.current_step = 0  # 当前执行步骤
        self.execution_id = datetime.now().strftime("%Y%m%d%H%M%S")  # 唯一执行ID
        self.start_time = datetime.now()
        self.branch_data = {}  # 存储分支路径数据
        self.predecessor_outputs = {}  # 存储前置节点的输出

    def add_data(self, key, value):
        """添加数据到上下文"""
        self.data[key] = value

    def get_data(self, key, default=None):
        """从上下文获取数据"""
        return self.data.get(key, default)

    def log_progress(self):
        """记录执行进度"""
        elapsed = datetime.now() - self.start_time
        logger.info(
            f"步骤 {self.current_step} 完成 | 执行ID: {self.context.execution_id} | 耗时: {elapsed.total_seconds():.2f}s")

    def set_branch_data(self, branch_id, data):
        """设置分支数据"""
        self.branch_data[branch_id] = data

    def get_branch_data(self, branch_id):
        """获取分支数据"""
        return self.branch_data.get(branch_id)

    def set_predecessor_output(self, node_id, output):
        """存储前置节点的输出"""
        self.predecessor_outputs[node_id] = output

    def get_predecessor_output(self, node_id):
        """获取前置节点的输出"""
        return self.predecessor_outputs.get(node_id)



class WorkflowEngine:
    """工作流引擎"""

    def __init__(self, workflow_config, params, initial_data=None):
        """
        Initializes the workflow executor with configuration, parameters, and optional initial data.
        
        Args:
            workflow_config: Configuration object defining the workflow structure.
            params: Parameters used for agent execution strategy.
            initial_data (dict, optional): Initial context data to populate. Defaults to None.
        
        The constructor:
        1. Stores workflow config and parameters
        2. Initializes a MultipleAgentContext
        3. Adds any initial data to the context
        4. Registers node executors for different node types
        5. Builds the execution graph
        """
        self.workflow_config = workflow_config
        self.context = MultipleAgentContext()
        self.params = params
        logger.info(f"执行工作流引擎参数 params:{params}")
        # 添加初始数据到上下文
        if initial_data:
            for key, value in initial_data.items():
                self.context.add_data(key, value)

        # 注册节点类型对应的执行器
        self.executor_registry = {
            "start": StartNodeExecutor,
            "agent": lambda ctx, **kwargs: AgentNodeExecutor(
                ctx,
                AgentProxyStrategy(self.params),
                **kwargs
            ),
            "condition": ConditionNodeExecutor,
            "end": EndNodeExecutor
        }

        # 构建节点执行图
        self.build_execution_graph()

    def build_execution_graph(self):
        """构建节点执行图"""
        # 1. 创建节点ID到节点的映射
        self.nodes = {node['id']: node for node in self.workflow_config['nodes']}

        # 2. 创建连接关系映射
        self.outgoing_edges = {}
        self.incoming_edges = {}

        for edge in self.workflow_config['edges']:
            source = edge['source']
            target = edge['target']

            # 处理源节点到目标节点的映射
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
        self.start_node = None
        for node in self.workflow_config['nodes']:
            if node['node_type'] == 'start':
                self.start_node = node
                break

        if not self.start_node:
            raise ValueError("工作流配置中未找到开始节点")

    async def execute_node(self, node, task_id):
        """执行单个节点"""
        node_id = node['id']
        node_type = node['node_type']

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
                # 处理条件分支
                if current_node['node_type'] == 'condition' and edge.get('condition'):
                    # 获取条件评估结果
                    condition_result = self.context.get_data(f'condition_{node_id}', False)

                    # 检查边条件是否满足
                    condition_met = False
                    if edge['condition'] == 'true' and condition_result:
                        condition_met = True
                    elif edge['condition'] == 'false' and not condition_result:
                        condition_met = True

                    if condition_met:
                        next_nodes.append(self.nodes[edge['target']])
                else:
                    # 无条件边，直接添加
                    next_nodes.append(self.nodes[edge['target']])

        return next_nodes

    async def execute_workflow(self, task_id):
        """执行工作流"""
        # 记录开始时间
        start_time = time.time()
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
            result = await self.execute_node(current_node, task_id)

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

        end_time = time.time()
        duration = end_time - start_time
        logger.warning(f"接口执行时长: {duration:.6f}秒")
        return results


# 更新后的工作流配置（包含多个Agent节点）
workflow_json = """
{
    "_id": "6879fcf9266d1201db3ad869",
    "name": "agent_workflow",
    "parentId": "None",
    "nodes": [
        {
            "id": "1",
            "type": "start",
            "position": {"x": 25, "y": 300},
            "data": {"validTarget": "2", "validSource": "0"},
            "label": "start"
        },
        {
            "id": "2",
            "type": "end",
            "position": {"x": 1000, "y": 300},
            "data": {},
            "label": "end"
        },
        {
            "id": "3",
            "type": "agent",
            "position": {"x": 539, "y": 309},
            "data": {"title": "agent proxy", "strategy": "text2sql"},
            "label": "agent node"
        }
    ],
    "edges": [
        {
            "id": "edge-1-3",
            "source": "1",
            "target": "3",
            "data": {}
        },
        {
            "id": "edge-3-2",
            "source": "3",
            "target": "2",
            "data": {}
        }
    ]
}
"""



async def main():
    # 解析工作流配置
    workflow_config = json.loads(workflow_json)

    # 创建并执行工作流，添加初始数据
    # engine = WorkflowEngine(
    #     workflow_config, 
    #     {"query": "VIP用户数据"},
    #     initial_data={'user_type': 'vip'}  # 添加初始数据
    # )
    engine = WorkflowEngine(
        workflow_config,
        {"query": "VIP用户数据"}
    )
    execution_results = await engine.execute_workflow()

    # 输出执行结果
    logger.info("\n工作流执行摘要:")
    for result in execution_results:
        status = result['result'].get('status', 'unknown')
        if result['node_type'] == 'condition':
            condition_result = result['result'].get('condition_result', False)
            status += f" (结果: {condition_result})"
        elif result['node_type'] == 'agent':
            agent_result = result['result'].get('result', {})
            status += f" (输出: {str(agent_result)[:50]}...)"
        logger.info(f"节点 {result['node_id']} ({result['node_type']}): {status}")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    asyncio.run(main())
