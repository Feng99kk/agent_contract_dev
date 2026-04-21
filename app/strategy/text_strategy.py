
from pathlib import Path
from typing import List
from langchain_core.documents import Document
from langchain_community.document_loaders import (
    TextLoader, UnstructuredMarkdownLoader
)

from app.strategy.document_loder_strategy import DocumentLoaderStrategy
import logging

logger = logging.getLogger("TextMarkdownStrategy")

# 抽象策略接口 - 新增分片处理方法


# TXT/Markdown策略 - 重写文本文件分片合并
# TXT/Markdown策略 - 增强编码兼容性和错误处理

class TextMarkdownStrategy(DocumentLoaderStrategy):
    def load(self, file_path: str) -> List[Document]:
        """加载文本文件，支持多种编码格式"""
        ext = Path(file_path).suffix.lower()
        try:
            if ext == ".md":
                loader = UnstructuredMarkdownLoader(
                    file_path,
                    mode="single",
                    strategy="fast"
                )
                return loader.load()
            else:  # .txt 文件，重点处理编码问题
                # 尝试常见编码格式（解决中文编码问题）
                encodings_to_try = ["utf-8", "gbk", "gb2312", "utf-16", "latin-1"]
                for encoding in encodings_to_try:
                    try:
                        loader = TextLoader(
                            file_path,
                            encoding=encoding
                        )
                        docs = loader.load()
                        logger.info(f"成功加载TXT文件（编码：{encoding}）：{file_path}")
                        return docs
                    except UnicodeDecodeError:
                        continue  # 尝试下一种编码
                    except Exception as e:
                        logger.warning(f"编码{encoding}加载失败：{str(e)}")
                        continue

                # 如果所有编码都失败，尝试二进制模式读取并清理
                logger.warning(f"所有编码尝试失败，使用二进制模式修复：{file_path}")
                with open(file_path, 'rb') as f:
                    content = f.read()
                # 清理不可见字符和错误编码
                content = content.decode('utf-8', errors='replace').replace('\ufffd', '?')
                return [Document(
                    page_content=content,
                    metadata={"source": file_path, "encoding": "repaired"}
                )]

        except Exception as e:
            # 详细记录错误信息，便于排查
            logger.error(f"TXT/Markdown文件加载失败：{file_path}，错误详情：{str(e)}",
                         exc_info=True)  # 记录完整堆栈信息
            raise ValueError(f"Error loading {file_path}：{str(e)}")  # 传递详细错误

    def get_file_type(self) -> List[str]:
        return [".txt", ".md"]

    def merge_chunks(self, chunk_files: List[str], output_path: str) -> None:
        """文本文件合并（处理编码）"""
        with open(output_path, 'w', encoding='utf-8') as outfile:
            for chunk_path in chunk_files:
                with open(chunk_path, 'r', encoding='utf-8', errors='replace') as infile:
                    outfile.write(infile.read())