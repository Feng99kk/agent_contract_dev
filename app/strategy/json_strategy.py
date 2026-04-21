import json
from typing import List, Dict, Any
from langchain_core.documents import Document

from app.strategy.document_loder_strategy import DocumentLoaderStrategy
import logging

logger = logging.getLogger("JsonStrategy")
# JSON策略 - 重写文本合并
# JSON策略 - 改进解析逻辑，避免超长内容
class JsonStrategy(DocumentLoaderStrategy):
    def __init__(self):
        self.max_single_content_length = 150000  # 单个文档最大长度，小于Milvus的限制
        self.encoding = "utf-8"

    def fix_garbled_text(text: str) -> str:
        """
        修复因编码错误导致的中文乱码（如UTF-8被当作latin-1解码的情况）
        """
        if not text:
            return text
        try:
            # 尝试将乱码字符串还原为UTF-8
            return text.encode('latin-1').decode('utf-8')
        except (UnicodeEncodeError, UnicodeDecodeError):
            # 还原失败时尝试其他编码组合
            try:
                return text.encode('gbk', errors='replace').decode('gbk', errors='replace')
            except:
                return text  # 最终无法修复则返回原始字符串

    def load(self, file_path: str) -> List[Document]:
        def metadata_func(record: Any, metadata: Dict[str, Any]) -> Dict[str, Any]:
            if isinstance(record, dict):
                metadata["json_key"] = record.get("id", "unknown")
                metadata["content_type"] = "dict"
            elif isinstance(record, list):
                metadata["json_key"] = f"list_{len(record)}_items"
                metadata["content_type"] = "list"
            else:
                metadata["json_key"] = "primitive_value"
                metadata["content_type"] = type(record).__name__
            return metadata

        def fix_garbled_text(text: str) -> str:
            """
            修复因编码错误导致的中文乱码（如UTF-8被当作latin-1解码的情况）
            """
            if not text:
                return text
            try:
                # 尝试将乱码字符串还原为UTF-8
                return text.encode('latin-1').decode('utf-8')
            except (UnicodeEncodeError, UnicodeDecodeError):
                # 还原失败时尝试其他编码组合
                try:
                    return text.encode('gbk', errors='replace').decode('gbk', errors='replace')
                except:
                    return text  # 最终无法修复则返回原始字符串

        # 处理JSON转义字符（解决编码问题）
        def unescape_json(data):
            """处理转义字符并修复可能的乱码"""
            if isinstance(data, str):
                try:
                    # 先处理Unicode转义
                    processed = data.encode('utf-8').decode('unicode_escape')
                    # 再修复可能的乱码
                    return fix_garbled_text(processed)
                except UnicodeDecodeError:
                    processed = data.encode('utf-8', errors='replace').decode('unicode_escape', errors='replace')
                    return fix_garbled_text(processed)
                except UnicodeEncodeError:
                    return fix_garbled_text(data)
            elif isinstance(data, list):
                return [unescape_json(item) for item in data]
            elif isinstance(data, dict):
                return {k: unescape_json(v) for k, v in data.items()}
            return data

        def json_parser(file_path: str) -> List[Any]:
            with open(file_path, 'r', encoding=self.encoding) as f:
                data = json.load(f)
            # 解码转义字符
            data = unescape_json(data)

            # 标准化输出为列表
            if isinstance(data, dict):
                return [data]
            elif isinstance(data, list):
                return data
            else:
                return [data]

        # 加载原始JSON数据
        raw_data = json_parser(file_path)
        documents = []

        for i, item in enumerate(raw_data):
            # 提取内容并处理超长问题
            content = self._extract_and_split_content(item)

            # 为每个分片创建文档
            for chunk_idx, chunk_content in enumerate(content):
                doc = Document(
                    page_content=chunk_content,
                    metadata={
                        "source": file_path,
                        "item_index": i,
                        "chunk_index": chunk_idx,
                        "total_chunks": len(content),
                        "file_type": "json",
                        "content_length": len(chunk_content)
                    }
                )
                documents.append(doc)

        logger.info(f"JSON文件加载完成：{file_path}，生成{len(documents)}个文档")
        return documents

    def _extract_and_split_content(self, data: Any) -> List[str]:
        """提取内容并在必要时分割"""
        # 提取内容
        if isinstance(data, dict):
            # 优先提取明显的内容字段
            content_fields = ["content", "text", "output", "description", "内容", "文本"]
            for field in content_fields:
                if field in data and isinstance(data[field], str):
                    content = data[field]
                    break
            else:
                # 没有明显内容字段，转换整个字典为字符串
                content = json.dumps(data, ensure_ascii=False, indent=2)
        elif isinstance(data, list):
            # 递归处理列表
            items_content = []
            for item in data:
                items_content.extend(self._extract_and_split_content(item))
            return items_content
        else:
            content = str(data)

        # 处理超长内容
        chunks = []
        if len(content) > self.max_single_content_length:
            logger.warning(f"JSON内容超长（{len(content)}字符），进行分割")
            # 按最大长度分割
            for i in range(0, len(content), self.max_single_content_length):
                chunks.append(content[i:i + self.max_single_content_length])
            return chunks
        return [content]

    def get_file_type(self) -> List[str]:
        return [".json"]

    def merge_chunks(self, chunk_files: List[str], output_path: str) -> None:
        """JSON文件合并（处理编码）"""
        with open(output_path, 'w', encoding='utf-8') as outfile:
            for chunk_path in chunk_files:
                with open(chunk_path, 'r', encoding='utf-8') as infile:
                    outfile.write(infile.read())