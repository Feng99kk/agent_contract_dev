import time
from app.tasks import hello_task, process_data, heavy_computation

def main():
    # 1. 调用基础任务（异步）
    hello_future = hello_task.delay()
    print(f"基础任务 ID: {hello_future.id}")

    # 2. 调用带参数的任务
    data = {'a': 10, 'b': 20, 'c': 30}
    process_future = process_data.delay(data, multiplier=2)
    print(f"数据处理任务 ID: {process_future.id}")

    # 3. 调用重型任务
    heavy_future = heavy_computation.delay(10**7)  # 计算 0~10^7 的平方和
    print(f"重型计算任务 ID: {heavy_future.id}")

    # 等待任务完成并获取结果
    print("\n等待任务完成...")
    time.sleep(5)  # 等待部分任务完成

    # 检查任务状态并获取结果
    print(f"\n基础任务状态: {hello_future.status}")
    if hello_future.ready():
        print(f"基础任务结果: {hello_future.result}")

    print(f"\n数据处理任务状态: {process_future.status}")
    if process_future.ready():
        print(f"数据处理任务结果: {process_future.result}")

    print(f"\n重型计算任务状态: {heavy_future.status}")
    if heavy_future.ready():
        print(f"重型计算任务结果: {heavy_future.result}")

if __name__ == "__main__":
    main()