import json
from abc import ABC, abstractmethod
import logging
from datetime import datetime
import asyncio
from concurrent.futures import ThreadPoolExecutor

from app.context.agent.strategy.ai_agent_strategy import AIAgentManager
from app.context.agent.strategy.text2_sql_strategy import Text2SqlStrategy
from app.context.agent.strategy.data_analysis_strategy import DataAnalysisStrategy
from app.context.agent.strategy.report_generator_strategy import ReportGeneratorStrategy
from app.context.agent.strategy.merge_report_strategy import MergeReportStrategy
from app.context.agent.strategy.question_format_strategy import QuestionFormatStrategy
from app.utils.data_handler import transfer_data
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


class NodeExecutor(ABC):
    """节点执行器抽象基类"""

    def __init__(self, context, **kwargs):
        self.context = context

    @abstractmethod
    async def execute(self, node):
        """执行节点逻辑"""
        pass


class StartNodeExecutor(NodeExecutor):
    """开始节点执行器"""

    async def execute(self, node):
        logger.info(f"🏁 开始工作流执行: {node.get('label', '')}")
        self.context.add_data('workflow_start', datetime.now().isoformat())
        self.context.current_step += 1
        return {"status": "success", "message": "工作流已启动"}


class AgentNodeExecutor(NodeExecutor):
    """代理节点执行器"""

    def __init__(self, context, api_strategy=None, predecessor_ids=None, **kwargs):
        super().__init__(context)
        self.api_strategy = api_strategy or DefaultApiStrategy()
        self.predecessor_ids = predecessor_ids or []

    async def execute(self, node):
        node_id = node['id']
        title = node['data'].get('title', '未命名代理')
        strategy = node['data'].get('strategy', 'text2sql')  # 获取节点配置的策略
        prompt_setting = node['data'].get('prompt', '')  # 获取节点配置的prompt
        db_config = node['data'].get('db_config', {})  # 获取节点配置的db_config
        chat_config = node['data'].get('chat_config', {})  # 获取chatbox配置
        analysis_config = node['data'].get('analysis_config', {})  # 获取analysis_config配置
        echarts_type = node['data'].get('echarts_type', '')  # echarts图表类型，柱状图，折线图，饼图
        layout_type = node['data'].get('layout_type', '')
        logger.info(
            f"🤖 执行代理节点: {title} (ID: {node_id}), 策略: {strategy},提示词:{prompt_setting},数据库配置:{db_config}")

        # 收集前置节点的输出
        predecessors_data = {}
        for pred_id in self.predecessor_ids:
            output = self.context.get_predecessor_output(pred_id)
            if output is not None:
                predecessors_data[pred_id] = output
                logger.info(f"获取到前置节点 {pred_id} 的输出: {output}")

        # 准备API调用数据（包含前置节点输出）
        api_data = {
            'node_id': node_id,
            'title': title,
            'strategy': strategy,  # 传递策略类型
            'prompt_setting': prompt_setting,
            'db_config': db_config,
            'chat_config': chat_config,
            'analysis_config': analysis_config,
            'echarts_type': echarts_type,
            'layout_type': layout_type,
            'context': self.context.data,
            'position': node.get('position', {}),
            'predecessors_data': predecessors_data
        }

        # 异步执行策略
        loop = asyncio.get_running_loop()
        with ThreadPoolExecutor() as pool:
            result = await loop.run_in_executor(
                pool,
                self.api_strategy.execute,
                api_data
            )

        # 保存结果到上下文
        self.context.add_data(f'params_setting', prompt_setting)
        self.context.add_data(f'node_{node_id}', result)
        self.context.add_data(f'node_{node_id}_think', result)
        self.context.set_predecessor_output(node_id, result)  # 存储为后续节点的输入
        self.context.current_step += 1

        return result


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


class ApiStrategy(ABC):
    """API调用策略接口"""

    @abstractmethod
    def execute(self, api_data):
        """执行API调用"""
        pass


class AgentProxyStrategy(ApiStrategy):
    """代理API调用策略"""

    def __init__(self, params):
        self.params = params

    def execute(self, api_data):
        agent_title = api_data['title']
        agent_strategy = api_data.get('strategy', 'text2sql')  # 使用传递的策略类型
        # 从api_data中提取prompt_setting（来自节点配置）
        prompt_setting = api_data.get('prompt_setting', '')
        # 从api_data中提取prompt_setting（来自节点配置）
        analysis_config = api_data.get('analysis_config', {})
        # 取db配置信息
        db_config = api_data.get('db_config', {})
        # 获取chat_config
        chat_config = api_data.get('chat_config', {})
        echarts_type = api_data.get('echarts_type', '')
        layout_type = api_data.get('layout_type', '')
        task_id = api_data['context'].get('task_id', '')  # 关键修复
        logger.info(f"获取到task_id: {task_id} (来自上下文)")
        logger.info(
            f"🔧 调用代理API: {agent_title}, 策略: {agent_strategy},prompt：{prompt_setting},db_config:{db_config}")

        # 合并前置节点的输出到参数中
        # 合并参数：包含原始参数、前置节点数据、prompt_setting
        merged_params = {
            **self.params,
            'predecessors_data': api_data.get('predecessors_data', {}),
            'prompt_setting': prompt_setting,
            'db_config': db_config,
            'analysis_config': analysis_config,
            'echarts_type': echarts_type,
            'layout_type': layout_type,
            'chat_config': chat_config,
            'task_id': task_id
        }

        strategy = self.get_strategy(agent_strategy)  # 根据策略类型获取策略实现
        agent_manager = AIAgentManager(strategy)
        result = agent_manager.run_agent(merged_params)

        return {
            "status": "success",
            "api_name": agent_title,
            "strategy": agent_strategy,
            "result": result,
            "timestamp": datetime.now().isoformat()
        }

    def get_strategy(self, strategy_type):
        """根据策略类型获取策略实现"""
        strategies = {
            "default": DefaultApiStrategy(),
            "agent_proxy": Text2SqlStrategy(),
            "question_split": QuestionFormatStrategy(),
            "text2sql": Text2SqlStrategy(),
            "data_analysis": DataAnalysisStrategy(),
            "report_generator": ReportGeneratorStrategy(),
            "merge_report": MergeReportStrategy()
        }
        return strategies.get(strategy_type, DefaultApiStrategy())


class DefaultApiStrategy(ApiStrategy):
    """默认API调用策略"""

    def execute(self, api_data):
        logger.warning(f"⚠️ 使用默认API策略: {api_data}")
        return {
            "status": "default",
            "message": "未配置特定API策略",
            "api_name": api_data
        }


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


# workflow_json = """
# {
#     "_id": "6879fcf9266d1201db3ad869",
#     "name": "multi_agent_workflow",
#     "parentId": "None",
#     "nodes": [
#         {
#             "id": "1",
#             "type": "start",
#             "position": {"x": 25, "y": 300},
#             "data": {"validTarget": "2", "validSource": "0"},
#             "label": "start"
#         },
#         {
#             "id": "2",
#             "type": "end",
#             "position": {"x": 1000, "y": 300},
#             "data": {},
#             "label": "end"
#         },
#         {
#             "id": "3",
#             "type": "agent",
#             "position": {"x": 300, "y": 200},
#             "data": {"title": "data_collector", "strategy": "text2sql"},
#             "label": "数据收集"
#         },
#         {
#             "id": "4",
#             "type": "condition",
#             "position": {"x": 500, "y": 300},
#             "data": {"condition": "get('user_type') == 'vip'"},
#             "label": "VIP检查"
#         },
#         {
#             "id": "5",
#             "type": "agent",
#             "position": {"x": 700, "y": 200},
#             "data": {"title": "data_analyzer", "strategy": "data_analysis"},
#             "label": "数据分析"
#         },
#         {
#             "id": "6",
#             "type": "agent",
#             "position": {"x": 900, "y": 200},
#             "data": {"title": "report_generator", "strategy": "report_generator"},
#             "label": "报告生成"
#         }
#     ],
#     "edges": [
#         {
#             "id": "edge-1-4",
#             "source": "1",
#             "target": "4",
#             "data": {}
#         },
#         {
#             "id": "edge-4-3-true",
#             "source": "4",
#             "target": "3",
#             "data": {"condition": "true"}
#         },
#         {
#             "id": "edge-4-2-false",
#             "source": "4",
#             "target": "2",
#             "data": {"condition": "false"}
#         },
#         {
#             "id": "edge-3-5",
#             "source": "3",
#             "target": "5",
#             "data": {}
#         },
#         {
#             "id": "edge-5-6",
#             "source": "5",
#             "target": "6",
#             "data": {}
#         },
#         {
#             "id": "edge-6-2",
#             "source": "6",
#             "target": "2",
#             "data": {}
#         }
#     ]
# }
# """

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
