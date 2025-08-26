from io import BytesIO
from openpyxl import load_workbook
from typing import List, Dict, Optional
from nltk.tokenize import sent_tokenize
from enum import Enum
import docx
import PyPDF2
import nltk
import json
import os
import re
import logging
import shutil
import zipfile

logger = logging.getLogger(__name__)


# 修复NLTK资源文件损坏问题：增强版资源管理
def fix_nltk_resource(force_reinstall: bool = False):
    """彻底清理并重新安装NLTK分词资源，确保文件完整性"""
    # 强制指定NLTK数据目录（优先用户目录，避免权限问题）
    nltk_data_dir = os.path.join(os.path.expanduser("~"), "nltk_data")
    os.makedirs(nltk_data_dir, exist_ok=True)
    nltk.data.path.insert(0, nltk_data_dir)  # 优先使用此目录

    # 要处理的资源
    resources = ['punkt_tab', 'punkt']

    # 清理损坏资源
    for resource in resources:
        resource_path = os.path.join(nltk_data_dir, 'tokenizers', resource)
        if os.path.exists(resource_path) or force_reinstall:
            try:
                if os.path.isdir(resource_path):
                    shutil.rmtree(resource_path, ignore_errors=True)
                elif os.path.isfile(resource_path):
                    os.remove(resource_path)
                logger.info(f"已清理资源: {resource_path}")
            except Exception as e:
                logger.error(f"清理资源 {resource} 时出错: {str(e)}")

    # 下载并验证资源
    def download_and_verify(resource_name):
        try:
            # 下载资源
            nltk.download(resource_name, download_dir=nltk_data_dir, quiet=False)

            # 验证资源存在
            resource_path = nltk.data.find(f'tokenizers/{resource_name}')

            # 验证ZIP文件完整性（如果是ZIP）
            if resource_path.endswith('.zip'):
                try:
                    with zipfile.ZipFile(resource_path, 'r') as zf:
                        zf.testzip()  # 测试ZIP文件完整性
                    logger.info(f"{resource_name} ZIP文件验证通过")
                except zipfile.BadZipFile:
                    logger.error(f"{resource_name} 是损坏的ZIP文件")
                    return False
            return True
        except Exception as e:
            logger.error(f"{resource_name} 资源处理失败: {str(e)}")
            return False

    # 优先尝试punkt_tab，失败则使用punkt
    if download_and_verify('punkt_tab'):
        return True
    elif download_and_verify('punkt'):
        return True
    else:
        raise RuntimeError(
            "NLTK分词资源无法正常安装，请手动执行以下步骤：\n"
            "1. 打开Python终端\n"
            "2. 执行 import nltk\n"
            "3. 执行 nltk.download('punkt_tab')\n"
            f"4. 确保资源安装到: {nltk_data_dir}/tokenizers/"
        )


# 确保NLTK资源可用
try:
    # 检查资源是否可用
    try:
        nltk.data.find('tokenizers/punkt_tab')
        logger.info("已找到punkt_tab资源")
    except LookupError:
        nltk.data.find('tokenizers/punkt')
        logger.info("已找到punkt资源")
except LookupError:
    # 资源缺失，尝试修复
    logger.warning("NLTK资源缺失，正在修复...")
    if not fix_nltk_resource(force_reinstall=True):
        raise RuntimeError("NLTK资源修复失败，请手动安装")
except Exception as e:
    # 其他错误，强制修复
    logger.error(f"NLTK资源检查出错: {str(e)}，强制修复...")
    if not fix_nltk_resource(force_reinstall=True):
        raise RuntimeError("NLTK资源修复失败，请手动安装")


class FileType(Enum):
    """文件类型枚举，用于路由分片策略"""
    PDF = "pdf"
    WORD = "docx"
    EXCEL = "xlsx"
    TXT = "txt"
    JSON = "json"
    UNKNOWN = "unknown"


def get_file_type(file_name: str) -> FileType:
    """根据文件名后缀判断文件类型"""
    suffix = file_name.lower().split(".")[-1]
    if suffix in ["pdf"]:
        return FileType.PDF
    elif suffix in ["docx"]:
        return FileType.WORD
    elif suffix in ["xlsx", "xls"]:
        return FileType.EXCEL
    elif suffix in ["txt"]:
        return FileType.TXT
    elif suffix in ["json"]:
        return FileType.JSON
    else:
        return FileType.UNKNOWN


def extract_text_from_content(file_name: str, content: str or bytes) -> str:
    """从MinIO下载的内容中提取文本"""
    file_type = get_file_type(file_name)
    text = ""

    try:
        if file_type == FileType.PDF:
            with BytesIO(content) as f:
                reader = PyPDF2.PdfReader(f)
                for page_num, page in enumerate(reader.pages):
                    page_text = page.extract_text() or ""
                    text += f"\n==== 第{page_num + 1}页 ====\n{page_text}"

        elif file_type == FileType.WORD:
            with BytesIO(content) as f:
                doc = docx.Document(f)
                for para in doc.paragraphs:
                    if para.text.strip():
                        if para.style.name.startswith(("Heading", "标题")):
                            text += f"\n【标题】{para.text}\n"
                        else:
                            text += f"{para.text}\n"

        elif file_type == FileType.EXCEL:
            with BytesIO(content) as f:
                wb = load_workbook(f, read_only=True, data_only=True)
                for sheet_name in wb.sheetnames:
                    sheet = wb[sheet_name]
                    text += f"\n==== 工作表：{sheet_name} ====\n"
                    headers = [str(cell.value) if cell.value is not None else ""
                               for cell in sheet[1]] if sheet.max_row > 0 else []
                    text += f"表头：{','.join(headers)}\n"
                    for row in sheet.iter_rows(min_row=2, max_row=min(101, sheet.max_row), values_only=True):
                        row_data = [str(cell) if cell is not None else "" for cell in row]
                        text += f"数据行：{','.join(row_data)}\n"
                wb.close()

        elif file_type == FileType.TXT:
            text = content

        elif file_type == FileType.JSON:
            text = content

        else:
            if isinstance(content, bytes):
                text = content.decode('utf-8', errors='ignore')[:1024 * 1024]
            else:
                text = str(content)[:1024 * 1024]

    except Exception as e:
        raise ValueError(f"文件内容提取失败：{str(e)}")

    return text.strip()


def process_minio_file(file_name: str, content: str or bytes,
                       target_chunk_size: int = 1000,
                       max_chunk_size: int = 1500,
                       min_chunk_size: int = 300) -> List[Dict[str, str]]:
    """处理从MinIO下载的文件内容，根据文件类型进行自适应分片"""
    file_type = get_file_type(file_name)
    logger.info(f"开始处理文件：{file_name}，类型：{file_type.value}")

    try:
        raw_text = extract_text_from_content(file_name, content)
        if not raw_text:
            return [{"text": "文件无有效文本内容", "type": "error", "file_name": file_name}]

        # 根据文件类型选择分片策略
        if file_type == FileType.JSON:
            return _json_chunking(raw_text, min_chunk_size, file_name)
        elif file_type == FileType.EXCEL:
            return _excel_chunking(raw_text, target_chunk_size, max_chunk_size, min_chunk_size, file_name)
        elif file_type == FileType.WORD:
            return _semantic_chunking(raw_text, target_chunk_size, max_chunk_size,
                                      min_chunk_size, "【标题】", file_name)
        elif file_type == FileType.PDF:
            return _semantic_chunking(raw_text, target_chunk_size, max_chunk_size,
                                      min_chunk_size, "==== 第", file_name)
        else:
            return _semantic_chunking(raw_text, target_chunk_size, max_chunk_size,
                                      min_chunk_size, None, file_name)
    except Exception as e:
        logger.error(f"文件处理出错: {str(e)}")
        return [{"text": f"文件处理失败: {str(e)}", "type": "error", "file_name": file_name}]


def _json_chunking(json_text: str, min_chunk_size: int, file_name: str) -> List[Dict[str, str]]:
    """JSON文件分片策略：增强错误处理和格式验证"""
    try:
        # 尝试解析JSON
        json_data = json.loads(json_text)
        chunks = []

        if isinstance(json_data, list):
            for idx, item in enumerate(json_data):
                item_text = json.dumps(item, ensure_ascii=False, indent=2)
                if len(item_text) > 1500:
                    sub_chunks = _split_large_text(item_text, 1000, 1500, min_chunk_size)
                    for sub_idx, sub_chunk in enumerate(sub_chunks):
                        chunks.append({
                            "text": sub_chunk,
                            "type": "json_array_item",
                            "file_name": file_name,
                            "index": f"{idx}-{sub_idx}"
                        })
                else:
                    chunks.append({
                        "text": item_text,
                        "type": "json_array_item",
                        "file_name": file_name,
                        "index": str(idx)
                    })

        elif isinstance(json_data, dict):
            for key, value in json_data.items():
                value_text = json.dumps(value, ensure_ascii=False, indent=2)
                chunks.append({
                    "text": value_text,
                    "type": "json_object_key",
                    "file_name": file_name,
                    "key": key
                })

        else:
            chunks = _split_large_text(json_text, 1000, 1500, min_chunk_size)
            chunks = [{
                "text": c,
                "type": "json_raw",
                "file_name": file_name,
                "index": str(i)
            } for i, c in enumerate(chunks)]

        return chunks if chunks else [{
            "text": json_text,
            "type": "json_raw",
            "file_name": file_name
        }]
    except json.JSONDecodeError as e:
        # 增强JSON错误信息，显示问题位置
        error_msg = (f"JSON格式错误: {str(e)}，位置: 行 {e.lineno}, 列 {e.colno}\n"
                     f"问题片段: {json_text[max(0, e.pos - 20):e.pos + 20]}")
        logger.error(error_msg)

        # 尝试使用更健壮的方法进行文本拆分
        try:
            # 不使用NLTK分词，直接按字符长度拆分
            chunks = []
            start = 0
            while start < len(json_text):
                end = min(start + 1000, len(json_text))
                chunks.append(json_text[start:end])
                start = end

            return [{
                "text": c,
                "type": "json_invalid",
                "file_name": file_name,
                "error": error_msg,
                "index": str(i)
            } for i, c in enumerate(chunks)]
        except Exception as split_err:
            logger.error(f"JSON错误文本拆分失败: {str(split_err)}")
            return [{
                "text": f"JSON格式错误: {error_msg}",
                "type": "error",
                "file_name": file_name
            }]
    except Exception as e:
        return [{
            "text": f"JSON分片失败：{str(e)}",
            "type": "error",
            "file_name": file_name
        }]


def _excel_chunking(excel_text: str, target: int, max: int, min: int, file_name: str) -> List[Dict[str, str]]:
    """Excel文件分片策略：按工作表拆分"""
    sheet_chunks = re.split(r"(==== 工作表：.*? ====)", excel_text, flags=re.DOTALL)
    valid_chunks = []
    current_sheet = ""

    for chunk in sheet_chunks:
        if chunk.startswith("==== 工作表："):
            if current_sheet:
                valid_chunks.append(current_sheet)
            current_sheet = chunk
        else:
            current_sheet += chunk

    if current_sheet:
        valid_chunks.append(current_sheet)

    final_chunks = []
    for sheet_idx, sheet in enumerate(valid_chunks):
        if len(sheet) > max:
            sub_chunks = _split_large_text(sheet, target, max, min)
            for sub_idx, sub in enumerate(sub_chunks):
                final_chunks.append({
                    "text": sub,
                    "type": "excel_sheet_part",
                    "file_name": file_name,
                    "sheet_index": sheet_idx,
                    "part_index": sub_idx
                })
        else:
            final_chunks.append({
                "text": sheet,
                "type": "excel_sheet",
                "file_name": file_name,
                "sheet_index": sheet_idx
            })

    return final_chunks


def _semantic_chunking(
        text: str,
        target_size: int,
        max_size: int,
        min_size: int,
        split_marker: Optional[str],
        file_name: str
) -> List[Dict[str, str]]:
    """语义分片基础策略：按标记（标题/页面）+ 句子拆分"""
    try:
        if split_marker:
            parts = re.split(f"({split_marker}.*?)", text, flags=re.DOTALL)
            valid_parts = [p for p in parts if p.strip()]
        else:
            valid_parts = [text]

        chunks = []
        for part in valid_parts:
            if len(part) <= max_size:
                chunks.append(part)
            else:
                sub_chunks = _split_large_text(part, target_size, max_size, min_size)
                chunks.extend(sub_chunks)

        final_chunks = []
        for idx, chunk in enumerate(chunks):
            chunk = chunk.strip()
            if len(chunk) >= min_size:
                final_chunks.append({
                    "text": chunk,
                    "type": "semantic",
                    "file_name": file_name,
                    "index": idx
                })
            elif final_chunks:
                final_chunks[-1]["text"] += " " + chunk

        return final_chunks if final_chunks else [{
            "text": text,
            "type": "semantic",
            "file_name": file_name
        }]
    except Exception as e:
        logger.error(f"语义分片失败: {str(e)}")
        return [{
            "text": f"语义分片失败: {str(e)}",
            "type": "error",
            "file_name": file_name
        }]


def _split_large_text(text: str, target: int, max: int, min: int) -> List[str]:
    """基础文本拆分：增强错误处理，确保在NLTK失败时仍能工作"""
    try:
        # 尝试使用NLTK分词
        sentences = sent_tokenize(text)
    except Exception as e:
        logger.warning(f"NLTK分词失败: {str(e)}，将使用简单拆分")
        # NLTK失败时，使用简单的按标点符号拆分
        sentences = re.split(r'(?<=[.!?。！？])\s+', text)
        if not sentences or (len(sentences) == 1 and not sentences[0].strip()):
            # 如果拆分失败，直接按固定长度拆分
            sentences = [text[i:i + 500] for i in range(0, len(text), 500)]

    chunks = []
    current_chunk = ""

    for sentence in sentences:
        sentence = sentence.strip() + " "
        if len(current_chunk) + len(sentence) <= max:
            current_chunk += sentence
        else:
            if len(current_chunk) >= min:
                chunks.append(current_chunk)
                current_chunk = sentence
            else:
                current_chunk += sentence

    if current_chunk.strip():
        chunks.append(current_chunk)

    return chunks
