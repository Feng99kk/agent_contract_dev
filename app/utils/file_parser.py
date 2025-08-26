import os
import PyPDF2
import openpyxl
import markdown
import json
import pandas as pd
from bs4 import BeautifulSoup


class FileParser:
    @staticmethod
    def parse(file_path, file_type):
        if file_type == 'pdf':
            return FileParser.parse_pdf(file_path)
        elif file_type == 'docx':
            return FileParser.parse_docx(file_path)
        elif file_type in ['xlsx', 'xls']:
            return FileParser.parse_excel(file_path)
        elif file_type == 'txt':
            return FileParser.parse_txt(file_path)
        elif file_type in ['md', 'markdown']:
            return FileParser.parse_markdown(file_path)
        elif file_type == 'json':
            return FileParser.parse_json(file_path)
        elif file_type == 'csv':
            return FileParser.parse_csv(file_path)
        elif file_type == 'html':
            return FileParser.parse_html(file_path)
        else:
            return FileParser.parse_generic(file_path)

    @staticmethod
    def parse_pdf(file_path):
        text = ""
        with open(file_path, 'rb') as file:
            reader = PyPDF2.PdfReader(file)
            for page in reader.pages:
                text += page.extract_text() + "\n"
        return text

    @staticmethod
    def parse_docx(file_path):
        doc = Document(file_path)
        return "\n".join([para.text for para in doc.paragraphs])

    @staticmethod
    def parse_excel(file_path):
        wb = openpyxl.load_workbook(file_path)
        text = ""
        for sheet_name in wb.sheetnames:
            sheet = wb[sheet_name]
            text += f"Sheet: {sheet_name}\n"
            for row in sheet.iter_rows(values_only=True):
                text += "\t".join([str(cell) if cell is not None else "" for cell in row]) + "\n"
        return text

    @staticmethod
    def parse_txt(file_path):
        with open(file_path, 'r', encoding='utf-8') as file:
            return file.read()

    @staticmethod
    def parse_markdown(file_path):
        with open(file_path, 'r', encoding='utf-8') as file:
            md_text = file.read()
            return markdown.markdown(md_text)  # 返回HTML或纯文本

    @staticmethod
    def parse_json(file_path):
        with open(file_path, 'r', encoding='utf-8') as file:
            data = json.load(file)
            return json.dumps(data, indent=2)

    @staticmethod
    def parse_csv(file_path):
        df = pd.read_csv(file_path)
        return df.to_string(index=False)

    @staticmethod
    def parse_html(file_path):
        with open(file_path, 'r', encoding='utf-8') as file:
            soup = BeautifulSoup(file, 'html.parser')
            return soup.get_text()

    @staticmethod
    def parse_generic(file_path):
        try:
            with open(file_path, 'r', encoding='utf-8') as file:
                return file.read()
        except:
            return ""