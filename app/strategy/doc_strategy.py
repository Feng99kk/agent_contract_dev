from typing import List
from langchain_core.documents import Document
from langchain_community.document_loaders import (
    Docx2txtLoader
)

from app.strategy.document_loder_strategy import DocumentLoaderStrategy

import os

import logging

logger = logging.getLogger("DocStrategy")

# DOCX策略


# DOC策略（需安装Microsoft Word）
class DocStrategy(DocumentLoaderStrategy):
    def __init__(self):
        self._check_comtypes_client()  # 直接检查client模块

    def _check_comtypes_client(self):
        """强制检查comtypes.client是否存在"""
        try:
            # 直接导入client子模块，而非通过comtypes访问
            from comtypes import client
            # 进一步验证CreateObject是否可用
            assert hasattr(client, 'CreateObject'), "comtypes.client缺少CreateObject方法"
        except ImportError:
            raise ImportError(
                "comtypes库的client模块缺失，请执行：\n"
                "pip uninstall -y comtypes && pip install comtypes==1.1.14"
            )
        except AssertionError as e:
            raise ImportError(f"comtypes.client不完整：{str(e)}，请重新安装库")

    def load(self, file_path: str) -> List[Document]:
        try:
            # 显式导入client
            from comtypes import client
            word = client.CreateObject('Word.Application')  # 直接使用导入的client
            word.Visible = False

            file_path = os.path.abspath(file_path)
            doc = word.Documents.Open(file_path)

            temp_docx_path = os.path.splitext(file_path)[0] + ".docx"
            doc.SaveAs(temp_docx_path, FileFormat=12)
            doc.Close()
            word.Quit()

            # from langchain_community.document_loaders import Docx2txtLoader
            loader = Docx2txtLoader(temp_docx_path)
            docs = loader.load()

            if os.path.exists(temp_docx_path):
                os.remove(temp_docx_path)

            return docs

        except Exception as e:
            logger.error(f".doc文件处理失败：{file_path}，错误：{str(e)}")
            raise

    def get_file_type(self) -> List[str]:
        return [".doc"]
