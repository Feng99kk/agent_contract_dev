
from pathlib import Path
from typing import List, Dict, Tuple
from langchain_core.documents import Document
from app.strategy.json_strategy import JsonStrategy
from app.strategy.document_loder_strategy import DocumentLoaderStrategy
from app.strategy.text_strategy import TextMarkdownStrategy
from app.strategy.docx_strategy import DocxStrategy
from app.strategy.doc_strategy import DocStrategy
from app.strategy.excel_strategy import XlsxStrategy
from app.strategy.pdf_strategy import PdfStrategy
import os
import tempfile
import shutil
from uuid import uuid4
import logging

logger = logging.getLogger("DocumentLoaderFactory")


# 策略工厂 - 新增分片处理功能
class DocumentLoaderFactory:
    def __init__(self):
        self.strategies: List[DocumentLoaderStrategy] = [
            TextMarkdownStrategy(),
            DocxStrategy(),
            DocStrategy(),
            PdfStrategy(),
            XlsxStrategy(),
            JsonStrategy()
        ]
        # 建立文件类型到策略的映射
        self.type_strategy_map: Dict[str, DocumentLoaderStrategy] = {}
        for strategy in self.strategies:
            for file_type in strategy.get_file_type():
                self.type_strategy_map[file_type] = strategy

    def get_strategy(self, file_path: str) -> DocumentLoaderStrategy:
        """根据文件路径获取对应的加载策略"""
        ext = Path(file_path).suffix.lower()
        if ext not in self.type_strategy_map:
            raise ValueError(f"不支持的文件类型：{ext}，支持类型：{list(self.type_strategy_map.keys())}")
        return self.type_strategy_map[ext]

    def load_document(self, file_path: str) -> List[Document]:
        """统一加载接口：自动选择策略"""
        if not Path(file_path).exists():
            raise FileNotFoundError(f"文件不存在：{file_path}")
        strategy = self.get_strategy(file_path)
        logger.info(f"执行解析策略:{strategy}｝")
        return strategy.load(file_path)

    def merge_and_load_chunks(self,
                              chunk_files: List[Tuple[str, int]],  # (文件路径, 分片序号)
                              original_filename: str) -> List[Document]:
        """
        合并分片文件并加载

        参数:
            chunk_files: 包含分片文件路径和序号的元组列表
            original_filename: 原始文件名（用于确定文件类型）

        返回:
            加载后的Document列表
        """
        # 按分片序号排序
        sorted_chunks = sorted(chunk_files, key=lambda x: x[1])
        sorted_chunk_paths = [path for path, _ in sorted_chunks]

        # 获取文件扩展名
        ext = Path(original_filename).suffix.lower()
        if ext not in self.type_strategy_map:
            raise ValueError(f"不支持的分片文件类型：{ext}")

        # 创建临时文件用于合并
        temp_dir = tempfile.mkdtemp()
        try:
            # 生成临时文件名
            temp_filename = f"{uuid4()}{ext}"
            temp_path = os.path.join(temp_dir, temp_filename)

            # 获取对应策略并合并分片
            strategy = self.type_strategy_map[ext]
            strategy.merge_chunks(sorted_chunk_paths, temp_path)

            # 加载合并后的文件
            return strategy.load(temp_path)

        finally:
            # 清理临时目录
            shutil.rmtree(temp_dir, ignore_errors=True)


# 单例工厂
loader_factory = DocumentLoaderFactory()
