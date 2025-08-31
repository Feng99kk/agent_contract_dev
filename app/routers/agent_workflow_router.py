import uuid
import json
import asyncio
import redis.asyncio as redis
from fastapi import Depends, BackgroundTasks
from typing import Dict, Any, List
import logging
from datetime import datetime
from bson import ObjectId

from .base_router import BaseRouter
from ..dependencies import get_db
from ..services.workflow_config_service import WorkflowConfigService
from ..schemas.common import ApiResponse
from ..api.vanna_proxy_api import VannaProxyApi, SQLRequest
from ..exceptions import (
    NotFoundException,
    DatabaseException,
    ValidationException,
    TimeoutException
)
from app.config import Settings
# 导入工作流引擎相关类
from ..context.multiple_agent_context import WorkflowEngine
from ..utils.data_handler import get_redis_client,get_redis_pool

logger = logging.getLogger(__name__)
workflow_service = WorkflowConfigService()

class AgentWorkflowRouter(BaseRouter):
    def __init__(self):
        logger.info("Initializing AgentWorkflowRouter")
        super().__init__()
        self.router = self._register_routes()
        self.redis_pool =  get_redis_pool()

    def _register_routes(self):
        """注册所有路由处理方法"""
        self.router.post("/run_workflow", response_model=ApiResponse,
                         summary="执行工作流",
                         description="提交工作流执行请求，返回任务ID，后台异步执行",
                         tags=["工作流管理"]
                         )(self.run_workflow)
        self.router.get("/taskStatus/{task_id}", response_model=ApiResponse,
                        summary="查询任务状态",
                        description="根据任务ID查询工作流执行状态和进度",
                        tags=["任务管理"]
                        )(self.get_task_status)
        self.router.get("/sse/{task_id}",
                        summary="实时任务更新",
                        description="通过SSE（Server-Sent Events）接收任务实时更新",
                        tags=["实时通知"]
                        )(self.sse_updates)
        self.router.post("/testDbConnect", response_model=ApiResponse,
                         summary="测试数据库连接",
                         description="验证与数据库的连接是否正常",
                         tags=["系统工具"]
                         )(self.test_db_connect)
        return self.router

    async def run_workflow(
            self,
            data: Dict[str, Any],
            background_tasks: BackgroundTasks,
            redis_client: redis.Redis = Depends(get_redis_client)  # 注入客户端
    ):
        """执行工作流 - 立即返回任务ID，后台异步执行"""
        try:
            logger.info(f"接收请求数据: {data}")

            # 提取参数
            workflow_name = data.get("workflow_name", "")

            if not workflow_name:
                raise ValidationException("缺少工作流名称参数")

            # 生成任务ID
            task_id = str(uuid.uuid4())


            # redis_client = redis.Redis(connection_pool=redis_pool)

            # 创建初始任务状态
            initial_status = {
                "task_id": task_id,
                "status": "pending",
                "progress": 0,
                "workflow_name": workflow_name,
                "created_at": datetime.now().isoformat(),
                "updated_at": datetime.now().isoformat(),
                "input_data": data,
                "result": None,
                "execution_results": [],
                "current_step": "初始化工作流"
            }
            # 保存到Redis
            await redis_client.set(f"task:{task_id}", self._serialize_for_redis(initial_status))

            # 在后台启动工作流执行
            background_tasks.add_task(self._execute_workflow_background, task_id, data, workflow_name)

            # 立即返回任务ID和状态
            return ApiResponse(
                status=200,
                message="工作流已开始执行",
                data={
                    "task_id": task_id,
                    "status": "in_progress",
                    "message": "工作流正在后台执行，请使用task_id查询状态或订阅SSE更新"
                }
            )

        except (ValidationException, NotFoundException, TimeoutException) as e:
            raise
        except Exception as e:
            logger.error(f"执行工作流失败: {str(e)}", exc_info=True)
            raise DatabaseException(f"执行工作流时发生错误: {str(e)}") from e

    async def _execute_workflow_background(self, task_id: str, data: Dict[str, Any], workflow_name: str):
        """后台执行工作流"""
        logger.info(f"_execute_workflow_background...redis_pool:{self.redis_pool}")
        redis_client = redis.Redis(connection_pool=self.redis_pool)
        # 手动调用依赖函数，获取客户端（自带 redis_pool 非空校验）
        # redis_client = await get_redis_client()  # 关键修改：替换原 redis.Redis(...)
        try:
            # 更新任务状态为运行中
            await self._update_task_status(
                redis_client, task_id,
                status="in progress",
                progress=0,
                current_step="查询工作流配置"
            )

            # 查询工作流配置
            param = {"name": workflow_name}
            queryset = workflow_service.find_workflow_config_by_param(param)

            if not queryset:
                raise NotFoundException(f"未找到名称为 '{workflow_name}' 的工作流配置")

            # 转换为字典格式
            workflow_config = queryset.first().to_dict()

            # 更新状态
            await self._update_task_status(
                redis_client, task_id,
                progress=10,
                current_step="创建工作流引擎"
            )

            # 创建并执行工作流
            engine = WorkflowEngine(workflow_config, data)

            # 更新状态
            await self._update_task_status(
                redis_client, task_id,
                progress=20,
                current_step="开始执行工作流"
            )

            # 执行工作流（带超时）
            try:
                execution_results = await asyncio.wait_for(
                    engine.execute_workflow(task_id),
                    timeout=900
                )
            except asyncio.TimeoutError:
                raise TimeoutException("工作流执行超时（超过15分钟），请优化节点或延长超时时间")

            # 处理执行结果 - 确保数据可序列化
            processed_results = self._generate_execution_result(execution_results)
            serializable_results = self._make_serializable(processed_results)

            # 更新状态
            await self._update_task_status(
                redis_client, task_id,
                progress=80,
                current_step="处理执行结果",
                execution_results=serializable_results
            )

            # 处理倒数第二个节点结果
            agent_result = self._process_second_last_node(execution_results)
            serializable_agent_result = self._make_serializable(agent_result)

            # 更新任务状态为完成
            await self._update_task_status(
                redis_client, task_id,
                status="completed",
                progress=100,
                current_step="工作流完成",
                result=serializable_agent_result,
                execution_results=serializable_results
            )

            # 发送完成事件
            sse_data = {
                "type": "workflow_completed",
                "task_id": task_id,
                "result": serializable_agent_result,
                "execution_results": serializable_results
            }
            await redis_client.publish(f"sse:{task_id}", self._serialize_for_redis(sse_data))

            logger.info(f"✅ 工作流执行完成，任务ID: {task_id}")

        except Exception as e:
            logger.error(f"后台执行工作流失败: {str(e)}", exc_info=True)

            # 更新任务状态为失败
            await self._update_task_status(
                redis_client, task_id,
                status="failed",
                current_step=f"错误: {str(e)}"
            )

            # 发送错误事件
            sse_data = {
                "type": "workflow_failed",
                "task_id": task_id,
                "error": str(e)
            }
            await redis_client.publish(f"sse:{task_id}", self._serialize_for_redis(sse_data))

    async def get_task_status(self, task_id: str):
        """获取任务状态"""
        redis_client = redis.Redis(connection_pool=self.redis_pool)

        # 从Redis获取任务状态
        status_data = await redis_client.get(f"task:{task_id}")
        if not status_data:
            raise NotFoundException("Task not found")

        # 反序列化并返回
        task_status = json.loads(status_data)

        return ApiResponse(
            status=200,
            message="success",
            data=task_status
        )

    async def sse_updates(self, task_id: str):
        """SSE端点，用于实时推送任务更新，修复JSON格式问题"""
        redis_client = redis.Redis(
            connection_pool=self.redis_pool,
            decode_responses=True,  # 自动将bytes解码为字符串
            socket_timeout=Settings.REDIS_SOCKET_TIMEOUT,  # 单次操作超时时间（秒）
            socket_connect_timeout=Settings.REDIS_SOCKET_CONNECT_TIMEOUT,  # 连接建立超时时间（秒）
            retry_on_timeout=True,  # 超时后自动重试（关键优化）
            max_connections=Settings.REDIS_MAX_CONNECTIONS  # 限制连接数（避免资源耗尽）
        )

        # 验证任务是否存在
        task_exists = await redis_client.exists(f"task:{task_id}")
        if not task_exists:
            raise NotFoundException("Task not found")

        # 创建SSE响应
        async def event_generator():
            pubsub = redis_client.pubsub()
            await pubsub.subscribe(f"sse:{task_id}")
            connection_active = True

            try:
                # 发送初始状态 - 增加JSON标准化处理
                initial_status = await redis_client.get(f"task:{task_id}")
                if initial_status:
                    try:
                        # 1. 解析原始数据（处理可能的格式问题）
                        initial_data = json.loads(initial_status)

                        # 2. 标准化处理：移除多余空格、确保键名正确
                        # 递归清理字典中的空格
                        def clean_data(data):
                            if isinstance(data, dict):
                                # 去除键名中的空格，递归处理值
                                return {k.strip(): clean_data(v) for k, v in data.items()}
                            elif isinstance(data, list):
                                return [clean_data(item) for item in data]
                            elif isinstance(data, str):
                                return data.strip()  # 去除字符串前后空格
                            return data

                        # 执行清理
                        cleaned_data = clean_data(initial_data)

                        # 3. 序列化时禁用额外空格，确保格式紧凑规范
                        yield f"data: {json.dumps({'type': 'initial_status', 'data': cleaned_data},separators=(',', ':'), ensure_ascii=False)}\n\n"

                        if cleaned_data.get('status') in ['completed', 'failed']:
                            connection_active = False

                    except json.JSONDecodeError as e:
                        logger.error(f"初始状态JSON解析失败: {str(e)}")
                        yield f"data: {json.dumps({'type': 'error','message': '初始状态数据格式错误'})}\n\n"

                # 监听Redis频道的新消息
                while connection_active:
                    message = await pubsub.get_message(ignore_subscribe_messages=True, timeout=10)

                    if message is not None and message['data'] is not None:
                        try:
                            # 对接收的消息也进行标准化处理
                            msg_data = json.loads(message['data'])

                            # 清理消息数据
                            cleaned_msg = clean_data(msg_data)

                            msg_type = cleaned_msg.get('type', 'unknown')
                            if msg_type in ['workflow_completed', 'workflow_failed']:
                                connection_active = False

                            # 标准化输出
                            yield f"data: {json.dumps(cleaned_msg,separators=(',', ':'),ensure_ascii=False)}\n\n"
                        except json.JSONDecodeError:
                            if message['data'].strip():
                                yield f"data: {json.dumps({'type': 'raw_message','content': message['data'].strip()}, separators=(',', ':'))}\n\n"
                    else:
                        yield ": heartbeat\n\n"

                    await asyncio.sleep(2)

                yield f"data: {json.dumps({'type': 'connection_closed','message': '任务已结束，连接关闭'}, separators=(',', ':'))}\n\n"

            except asyncio.CancelledError:
                logger.info(f"SSE connection closed by client for task {task_id}")
            finally:
                await pubsub.unsubscribe(f"sse:{task_id}")
                await pubsub.close()
                logger.info(f"SSE connection terminated for task {task_id}")

        from fastapi.responses import StreamingResponse
        return StreamingResponse(
            event_generator(),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
                "X-Accel-Buffering": "no",
                "Content-Type": "text/event-stream; charset=utf-8"
            }
        )

    async def _update_task_status(self, redis_client, task_id: str, **updates):
        """更新Redis中的任务状态"""
        # 获取当前状态
        current_status = await redis_client.get(f"task:{task_id}")
        if current_status:
            status_data = json.loads(current_status)
        else:
            status_data = {
                "task_id": task_id,
                "status": "pending",
                "progress": 0,
                "created_at": datetime.now().isoformat(),
                "updated_at": datetime.now().isoformat()
            }

        # 应用更新
        status_data.update(updates)
        status_data["updated_at"] = datetime.now().isoformat()

        # 确保数据可序列化
        serializable_data = self._make_serializable(status_data)

        # 保存到Redis
        await redis_client.set(f"task:{task_id}", self._serialize_for_redis(serializable_data))

        # 发送进度更新事件
        if "progress" in updates or "current_step" in updates:
            sse_data = {
                "type": "progress_update",
                "task_id": task_id,
                "progress": serializable_data.get("progress", 0),
                "current_step": serializable_data.get("current_step", ""),
                "status": serializable_data.get("status", "pending")
            }
            await redis_client.publish(f"sse:{task_id}", self._serialize_for_redis(sse_data))

        return status_data

    def _serialize_for_redis(self, data):
        """序列化数据以便存储到Redis，处理循环引用问题"""
        try:
            return json.dumps(data, default=self._json_serializer)
        except (TypeError, ValueError) as e:
            logger.warning(f"JSON序列化失败，使用安全序列化: {e}")
            # 使用安全序列化方法
            return json.dumps(self._make_serializable(data), default=self._json_serializer)

    def _json_serializer(self, obj):
        """JSON序列化器，处理无法序列化的对象"""
        if isinstance(obj, (datetime, ObjectId)):
            return str(obj)
        elif hasattr(obj, '__dict__'):
            return obj.__dict__
        else:
            return str(obj)

    def _make_serializable(self, obj, max_depth: int = 200):
        """
        迭代实现序列化，避免递归深度问题和列表索引越界
        max_depth: 限制最大嵌套深度，超过则截断
        """
        from collections import deque

        stack = deque()
        result_map = {}

        root_id = id(obj)
        stack.append((obj, 0, root_id, None, None))
        result_map[root_id] = None

        while stack:
            current_obj, current_depth, parent_id, parent_obj, parent_key = stack.pop()

            if current_depth > max_depth:
                processed = f"[Truncated at depth {max_depth}]"
            else:
                if isinstance(current_obj, (str, int, float, bool, type(None))):
                    processed = current_obj
                elif isinstance(current_obj, (datetime, ObjectId)):
                    processed = str(current_obj)
                elif isinstance(current_obj, dict):
                    processed = {}
                    # 遍历字典时按逆序入栈（保证处理顺序与原字典一致）
                    for k, v in reversed(current_obj.items()):
                        child_id = id(v)
                        stack.append((v, current_depth + 1, child_id, processed, k))
                        result_map[child_id] = None
                elif isinstance(current_obj, list):
                    # 关键修复：初始化列表时预设与原列表相同长度，避免索引越界
                    processed = [None] * len(current_obj)
                    # 逆序入栈，保证处理顺序正确
                    for i in reversed(range(len(current_obj))):
                        v = current_obj[i]
                        child_id = id(v)
                        stack.append((v, current_depth + 1, child_id, processed, i))
                        result_map[child_id] = None
                elif isinstance(current_obj, tuple):
                    # 关键修复：元组转换为同长度列表处理
                    processed = [None] * len(current_obj)
                    for i in reversed(range(len(current_obj))):
                        v = current_obj[i]
                        child_id = id(v)
                        stack.append((v, current_depth + 1, child_id, processed, i))
                        result_map[child_id] = None
                elif hasattr(current_obj, '__dict__'):
                    obj_dict = {k: v for k, v in current_obj.__dict__.items() if not k.startswith('_')}
                    processed = {}
                    for k, v in reversed(obj_dict.items()):
                        child_id = id(v)
                        stack.append((v, current_depth + 1, child_id, processed, k))
                        result_map[child_id] = None
                else:
                    processed = str(current_obj)

            result_map[id(current_obj)] = processed

            # 将处理结果关联到父对象
            if parent_obj is not None and parent_key is not None:
                if isinstance(parent_obj, dict):
                    parent_obj[parent_key] = processed
                elif isinstance(parent_obj, list):
                    # 再次校验索引是否有效（双重保险）
                    if 0 <= parent_key < len(parent_obj):
                        parent_obj[parent_key] = processed
                    else:
                        logger.warning(f"列表索引越界: 索引 {parent_key} 超出列表长度 {len(parent_obj)}")
                elif isinstance(parent_obj, tuple):
                    # 元组最终转换回tuple类型
                    result_map[parent_id] = tuple(parent_obj)

        return result_map[root_id]


    def _generate_execution_result(self, nodes_data: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """优化执行结果结构，减少嵌套层级"""
        execution_results = []
        for node in nodes_data:
            node_id = node.get('node_id')
            node_type = node.get('node_type')
            node_result = node.get('result', {})

            # 简化 node_result，只保留必要字段，减少嵌套
            safe_result = {
                "status": node_result.get('status'),
                "strategy": node_result.get('strategy'),
                "timestamp": node_result.get('timestamp'),
                # 只保留核心结果，过滤深层嵌套的冗余字段
                "result": node_result.get('result') if isinstance(node_result.get('result'),
                                                                  (str, int, float, bool, list, dict)) else str(
                    node_result.get('result'))
            }

            structured_node = {
                "node_id": node_id,
                "node_type": node_type,
                "status": safe_result.get('status'),
                "details": safe_result  # 使用简化后的结果
            }
            execution_results.append(structured_node)
        return execution_results

    def build_param(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """构建查询参数的辅助函数"""
        params = {}
        if data.get('name'):
            params['name'] = data.get('name')
        if data.get('id'):
            params['id'] = ObjectId(data.get('id'))
        return params

    def _to_dict(self, obj: Any) -> Any:
        """将MongoDB查询结果转换为可JSON序列化的字典"""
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

