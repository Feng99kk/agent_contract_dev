
from abc import ABC, abstractmethod
from typing import List
from langchain_core.documents import Document
import shutil
import logging

logger = logging.getLogger("DocumentLoaderStrategy")

class DocumentLoaderStrategy(ABC):
    @abstractmethod
    def load(self, file_path: str) -> List[Document]:
        """加载文档并返回Document列表"""
        pass

    @abstractmethod
    def get_file_type(self) -> List[str]:
        """返回支持的文件类型（如[".txt", ".md"]）"""
        pass

    def merge_chunks(self, chunk_files: List[str], output_path: str) -> None:
        """合并分片文件（默认实现适用于二进制文件）"""
        with open(output_path, 'wb') as outfile:
            for chunk_path in chunk_files:
                with open(chunk_path, 'rb') as infile:
                    shutil.copyfileobj(infile, outfile)
