import asyncio
import logging
from abc import ABC, abstractmethod

from app.utils.data_handler import update_task_status

logger = logging.getLogger(__name__)
class AIAgentStrategy():  
    """  
    抽象基类，定义AI生成工作流的策略接口。  
    """  
  
    async def execute(self, data):
        """  
        执行AI生成工作流的策略。  
          
        :param data: 输入数据  
        :return: 处理后的数据或结果  
        """  
        pass

    def update_task_status(self, params, extracted_content):
        task_id = params.get('task_id')
        show_think = params.get('show_think', False)
        logger.info(f"show_think:{show_think}:,\r\ntask_id:{task_id},extracted_content:{extracted_content}")
        if show_think:
            logger.info("将思考过程写入redis消息队列中。。。。。。")
            # 同步代码中调度异步函数：用 asyncio.run()
            self.update_task(task_id, extracted_content)
        else:
            logger.info("在前端不显示思考内容！")

    def update_task(self,task_id,extracted_content):
        # 同步代码中调度异步函数：用 asyncio.run()
        if task_id and extracted_content:
            try:
                # 关键：用 asyncio.run() 执行异步函数并等待结果
                asyncio.run(self._async_update_task_status(task_id, extracted_content))
                logger.info(f"任务 {task_id} 状态更新成功")
            except RuntimeError as e:
                # 处理「嵌套事件循环」错误（若当前线程已有事件循环）
                if "cannot be called from a running event loop" in str(e):
                    loop = asyncio.get_running_loop()
                    # 用当前事件循环创建任务并等待
                    loop.run_until_complete(self._async_update_task_status(task_id, extracted_content))
                else:
                    logger.error(f"更新任务 {task_id} 状态失败: {str(e)}", exc_info=True)
            except Exception as e:
                logger.error(f"更新任务 {task_id} 状态失败: {str(e)}", exc_info=True)

        # 封装异步逻辑为内部方法

    async def _async_update_task_status(self, task_id, content):
        await update_task_status(task_id, content)
class AIAgentManager:  
    """  
    AI工作流管理器，用于选择和执行适当的策略。  
    """  
      
    def __init__(self, strategy: AIAgentStrategy):  
        self.strategy = strategy  
      
    def run_agent(self, data):
        """  
        运行AI生成工作流。  
          
        :param data: 输入数据  
        :return: 处理后的数据或结果  
        """  
        return self.strategy.execute(data)

class ApiStrategy(ABC):
    """API调用策略接口"""

    @abstractmethod
    def execute(self, api_data):
        """执行API调用"""
        pass
