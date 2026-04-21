
from typing import List
from langchain_core.documents import Document
from langchain_community.document_loaders import (
    PDFPlumberLoader
)

from app.strategy.document_loder_strategy import DocumentLoaderStrategy
import logging

logger = logging.getLogger("PdfStrategy")

# PDF策略
class PdfStrategy(DocumentLoaderStrategy):
    def load(self, file_path: str) -> List[Document]:
        loader = PDFPlumberLoader(file_path)
        return loader.load()

    def get_file_type(self) -> List[str]:
        return [".pdf"]