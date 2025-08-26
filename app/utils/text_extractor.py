import os
import PyPDF2
import docx
import openpyxl
import json
import markdown
from bs4 import BeautifulSoup
import logging

logger = logging.getLogger(__name__)


def extract_text(file_path, file_type):
    if not os.path.exists(file_path):
        raise FileNotFoundError(f"File not found: {file_path}")

    # 根据文件类型选择解析器
    if file_type == 'pdf':
        return extract_pdf(file_path)
    elif file_type in ['doc', 'docx']:
        return extract_docx(file_path)
    elif file_type in ['xls', 'xlsx']:
        return extract_excel(file_path)
    elif file_type == 'txt':
        return extract_txt(file_path)
    elif file_type == 'md':
        return extract_markdown(file_path)
    elif file_type == 'json':
        return extract_json(file_path)
    elif file_type == 'sql':
        return extract_sql(file_path)
    else:
        # 尝试作为文本文件读取
        return extract_txt(file_path)


def extract_pdf(file_path):
    text = ""
    with open(file_path, 'rb') as f:
        reader = PyPDF2.PdfReader(f)
        for page in reader.pages:
            text += page.extract_text() + "\n"
    return text


def extract_docx(file_path):
    doc = docx.Document(file_path)
    return "\n".join([para.text for para in doc.paragraphs])


def extract_excel(file_path):
    wb = openpyxl.load_workbook(file_path)
    text = ""
    for sheet_name in wb.sheetnames:
        sheet = wb[sheet_name]
        text += f"Sheet: {sheet_name}\n"
        for row in sheet.iter_rows(values_only=True):
            row_text = [str(cell) if cell is not None else "" for cell in row]
            text += "\t".join(row_text) + "\n"
    return text


def extract_txt(file_path):
    with open(file_path, 'r', encoding='utf-8') as f:
        return f.read()


def extract_markdown(file_path):
    with open(file_path, 'r', encoding='utf-8') as f:
        md_text = f.read()
    # 转换为纯文本：先转换为HTML，再用BeautifulSoup提取文本
    html = markdown.markdown(md_text)
    soup = BeautifulSoup(html, 'html.parser')
    return soup.get_text()


def extract_json(file_path):
    with open(file_path, 'r', encoding='utf-8') as f:
        data = json.load(f)
    # 将JSON数据转换为字符串表示
    return json.dumps(data, ensure_ascii=False)


def extract_sql(file_path):
    # SQL文件直接作为文本处理
    return extract_txt(file_path)


