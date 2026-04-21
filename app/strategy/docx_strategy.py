
from typing import List
from langchain_core.documents import Document
from langchain_community.document_loaders import (
    Docx2txtLoader
)

from app.strategy.document_loder_strategy import DocumentLoaderStrategy
import logging

logger = logging.getLogger("DocxStrategy")
class DocxStrategy(DocumentLoaderStrategy):
    def load(self, file_path: str) -> List[Document]:
        loader = Docx2txtLoader(file_path)
        return loader.load()

    def get_file_type(self) -> List[str]:
        return [".docx"]