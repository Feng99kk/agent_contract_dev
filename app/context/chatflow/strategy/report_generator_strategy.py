from datetime import datetime

from app.context.chatflow.strategy.base_strategy import BaseStrategy


class ReportGeneratorStrategy(BaseStrategy):
    """报告生成策略模拟"""

    def execute(self, params):
        return {
            "report_title": f"分析报告: {params.get('prompt_setting')}",
            "sections": ["摘要", "详细分析", "建议"],
            "generated_at": datetime.now().isoformat(),
            "source_data": params.get('predecessors_data')
        }