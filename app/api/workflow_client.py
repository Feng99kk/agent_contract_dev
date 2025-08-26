from fastapi import Depends, status
from typing import Dict, Any, List, Optional
import logging
import asyncio
from ..services.workflow_config_service import WorkflowConfigService
from ..schemas.common import ApiResponse
from ..exceptions import (
    NotFoundException,
    DatabaseException,
    ValidationException,
    TimeoutException
)
# 导入工作流引擎相关类
from ..context.multiple_agent_context import WorkflowEngine

logger = logging.getLogger(__name__)
workflow_service = WorkflowConfigService()

class WorkflowClient:
    def __init__(self):
        pass

    async def run_workflow(
            self,
            data: Dict[str, Any]
    ):
        """执行工作流"""
        try:
            logger.info(f"接收请求数据: {data}")

            # 提取参数
            workflow_name = data.get("workflow_name", "")

            if not workflow_name:
                raise ValidationException("缺少工作流名称参数")

            # 查询工作流配置
            param = {"name": workflow_name}
            queryset = workflow_service.find_workflow_config_by_param(param)

            if not queryset:
                raise NotFoundException(f"未找到名称为 '{workflow_name}' 的工作流配置")

            # 转换为字典格式
            workflow_config = queryset.first().to_dict()
            logger.info(f"开始执行工作流: {workflow_name}")

            # 创建并执行工作流
            engine = WorkflowEngine(workflow_config, data)

            try:
                # 带超时的异步执行（15分钟超时）
                execution_results = await asyncio.wait_for(
                    engine.execute_workflow(),
                    timeout=900
                )
            except asyncio.TimeoutError:
                raise TimeoutException("工作流执行超时（超过15分钟），请优化节点或延长超时时间")

            logger.info(f"✅ 工作流执行完结果: {execution_results}")

            # 记录执行摘要
            logger.info("工作流执行摘要:")
            for result in execution_results:
                status = result['result'].get('status', 'unknown')
                logger.info(f"节点 {result['node_id']} ({result['node_type']}): {status}")

            # 处理倒数第二个节点结果
            agent_result = self._process_second_last_node(execution_results)
            agent_results = [agent_result]
            resp = ApiResponse(
                status=200,
                message="success",
                data=agent_results
            )
            logger.info(f"得到工作流最后结果内容：{resp}")

            return resp

        except (ValidationException, NotFoundException, TimeoutException) as e:
            raise
        except Exception as e:
            logger.error(f"执行工作流失败: {str(e)}", exc_info=True)
            raise DatabaseException(f"执行工作流时发生错误: {str(e)}") from e

    def _process_second_last_node(self, nodes: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        处理节点列表，提取倒数第二个元素，并根据其strategy返回对应数据
        """
        # 容错处理：确保输入是列表且至少有2个元素
        if not isinstance(nodes, list) or len(nodes) < 2:
            return {}

        # 获取倒数第二个元素（索引-2）
        second_last_node = nodes[-2]

        # 提取该节点的result（默认空字典避免KeyError）
        node_result = second_last_node.get('result', {})

        # 获取strategy（核心判断依据）
        strategy = node_result.get('strategy')

        # 根据strategy处理并返回对应数据
        if strategy == 'merge_report':
            # merge_report：直接返回result下的result
            return node_result.get('result', {})

        elif strategy == 'report_generator':
            # report_generator：提取result下的answer，存入echarts键
            report_result = node_result.get('result', {})
            echarts_answer = report_result.get('answer')
            return {'echarts': echarts_answer}

        elif strategy == 'data_analysis':
            # data_analysis：提取result下的answer，存入data_analysis键
            analysis_result = node_result.get('result', {})
            analysis_answer = analysis_result.get('answer')
            return {'data_analysis': analysis_answer}

        elif strategy == 'text2sql':
            # text2sql：直接返回result下的result
            return node_result.get('result', [])

        else:
            # 未知strategy返回空字典
            return {}