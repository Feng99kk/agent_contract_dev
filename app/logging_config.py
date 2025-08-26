import logging
import sys
from celery.signals import setup_logging, worker_process_init


# 方案1：通过Celery的setup_logging信号配置（适用于所有模式）
@setup_logging.connect
def configure_logging(sender, **kwargs):
    """在Worker启动时配置日志"""
    # 清除所有现有日志处理器
    root = logging.getLogger()
    if root.handlers:
        for handler in root.handlers:
            root.removeHandler(handler)

    # 配置日志格式
    formatter = logging.Formatter(
        "%(asctime)s - %(levelname)s - %(module)s:%(lineno)d - %(message)s"
    )

    # 控制台输出（确保日志到stdout，Windows下更可靠）
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(formatter)

    # 设置日志级别
    root.setLevel(logging.INFO)
    root.addHandler(console_handler)


# 方案2：针对子进程初始化再配置一次（eventlet模式下可能需要）
@worker_process_init.connect(weak=False)
def init_worker_logging(**kwargs):
    """在每个Worker进程初始化时重新配置日志"""
    configure_logging(None)  # 复用上面的配置函数
