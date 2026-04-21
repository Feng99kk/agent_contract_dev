
from typing import List
from langchain_core.documents import Document
from langchain_community.document_loaders import (
    UnstructuredExcelLoader
)
from app.strategy.document_loder_strategy import DocumentLoaderStrategy

import logging

logger = logging.getLogger("XlsxStrategy")



# XLSX策略
class XlsxStrategy(DocumentLoaderStrategy):
    def load(self, file_path: str) -> List[Document]:
        loader = UnstructuredExcelLoader(
            file_path, mode="single", sheet_name=None  # 加载所有sheet
        )
        return loader.load()

    def get_file_type(self) -> List[str]:
        return [".xlsx"]