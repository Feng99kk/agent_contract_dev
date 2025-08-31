from fastapi import Depends, status
from typing import Dict, Any, List, Optional
import logging
import asyncio
from datetime import datetime

from .base_router import BaseRouter
from ..dependencies import get_db
from ..services.workflow_config_service import WorkflowConfigService
from ..schemas.common import ApiResponse
from ..api.vanna_proxy_api import VannaProxyApi,SQLRequest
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


class WorkflowRouter(BaseRouter):
    def __init__(self):
        logger.info("Initializing WorkflowRouter")
        super().__init__()
        self.router = self._register_routes()

    def _register_routes(self):
        """注册所有路由处理方法"""
        # 执行工作流
        self.router.post(
            "/runWorkflow",
            response_model=ApiResponse,
            summary="执行工作流",
            description="根据工作流配置启动工作流实例，支持传入运行时参数，返回执行状态和任务ID",
            tags=["工作流执行管理"]
        )(self.run_workflow)

        # 测试数据库连接
        self.router.post(
            "/testDbConnect",
            response_model=ApiResponse,
            summary="测试数据库连接",
            description="验证工作流所需的数据库连接配置是否有效，支持多种数据库类型的连接测试",
            tags=["系统工具"]
        )(self.test_db_connect)

        return self.router

    def build_param(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """构建查询参数的辅助函数"""
        from bson.objectid import ObjectId
        params = {}
        if data.get('name'):
            params['name'] = data.get('name')
        if data.get('id'):
            params['id'] = ObjectId(data.get('id'))
        return params

    def _to_dict(self, obj: Any) -> Any:
        """将MongoDB查询结果转换为可JSON序列化的字典"""
        from bson.objectid import ObjectId
        if isinstance(obj, dict):
            result = {}
            for k, v in obj.items():
                # 处理ObjectId
                if isinstance(v, ObjectId):
                    result[k] = str(v)
                # 处理datetime
                elif isinstance(v, datetime):
                    result[k] = v.isoformat()
                # 递归处理嵌套字典/列表
                elif isinstance(v, (dict, list)):
                    result[k] = self._to_dict(v)
                else:
                    result[k] = v
            return result
        elif isinstance(obj, list):
            return [self._to_dict(item) for item in obj]
        else:
            return obj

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

    async def test_db_connect(
            self,
            request: SQLRequest,
            db=Depends(get_db)
    ):
        """测试数据库连接"""
        try:
            logger.info(f"接收数据库连接测试请求: {request}")

            is_successful = VannaProxyApi.test_db_connect(request)
            logger.info(f"数据库连接测试结果: {is_successful}")

            return ApiResponse(
                status=200,
                message="success",
                data=is_successful
            )

        except Exception as e:
            logger.error(f"连接数据库失败: {str(e)}", exc_info=True)
            raise DatabaseException(f"连接数据库发生错误: {str(e)}") from e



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

    def _generate_execution_result(self, nodes_data: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        处理节点执行数据，生成结构化的execution_results
        """
        # 用于存储所有节点的结构化执行结果
        execution_results = []

        for node in nodes_data:
            # 提取节点基础信息
            node_id = node.get('node_id')
            node_type = node.get('node_type')
            node_result = node.get('result', {})  # 节点的执行结果详情

            # 结构化当前节点的执行信息
            structured_node = {
                "node_id": node_id,
                "node_type": node_type,
                "status": node_result.get('status'),  # 执行状态（success/completed等）
                "details": node_result  # 保留完整的结果详情
            }

            execution_results.append(structured_node)

        return execution_results

