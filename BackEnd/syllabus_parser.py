# -*- coding: utf-8 -*-
"""
syllabus_parser.py — 多格式教学大纲文本提取
支持：HTML、Word (.docx)、PDF (文本型)
"""

import io


def extract_text(file_bytes, filename):
    """
    根据文件扩展名提取纯文本
    返回: str 提取的文本内容
    """
    ext = filename.rsplit('.', 1)[-1].lower() if '.' in filename else ''

    if ext in ('html', 'htm'):
        return _extract_html(file_bytes)
    elif ext == 'docx':
        return _extract_docx(file_bytes)
    elif ext == 'pdf':
        return _extract_pdf(file_bytes)
    elif ext == 'txt':
        return _extract_txt(file_bytes)
    else:
        raise ValueError(f"不支持的文件格式: .{ext}，支持: html, docx, pdf, txt")


def _extract_html(file_bytes):
    """从 HTML 提取纯文本"""
    from bs4 import BeautifulSoup
    soup = BeautifulSoup(file_bytes, 'html.parser')
    # 移除 script/style 标签
    for tag in soup(['script', 'style', 'meta', 'link']):
        tag.decompose()
    text = soup.get_text(separator='\n')
    return _clean_text(text)


def _extract_docx(file_bytes):
    """从 Word 文档提取文本"""
    from docx import Document
    doc = Document(io.BytesIO(file_bytes))
    paragraphs = []
    for para in doc.paragraphs:
        if para.text.strip():
            paragraphs.append(para.text.strip())
    # 也提取表格中的文本
    for table in doc.tables:
        for row in table.rows:
            row_text = []
            for cell in row.cells:
                if cell.text.strip():
                    row_text.append(cell.text.strip())
            if row_text:
                paragraphs.append(' | '.join(row_text))
    return '\n'.join(paragraphs)


def _extract_pdf(file_bytes):
    """从 PDF 提取文本"""
    from PyPDF2 import PdfReader
    reader = PdfReader(io.BytesIO(file_bytes))
    pages = []
    for page in reader.pages:
        text = page.extract_text()
        if text:
            pages.append(text)
    return '\n\n'.join(pages)


def _extract_txt(file_bytes):
    """纯文本文件"""
    return file_bytes.decode('utf-8', errors='replace')


def _clean_text(text):
    """清理文本：合并多余空白、去除空行"""
    lines = []
    for line in text.split('\n'):
        stripped = line.strip()
        if stripped:
            lines.append(stripped)
    return '\n'.join(lines)


if __name__ == '__main__':
    # 自测：解析 spider/hello.html
    import os
    base = os.path.dirname(os.path.abspath(__file__))
    html_path = os.path.join(base, '..', 'spider', 'hello.html')
    if os.path.exists(html_path):
        with open(html_path, 'rb') as f:
            content = f.read()
        text = extract_text(content, 'hello.html')
        print(f"Extracted {len(text)} chars from hello.html")
        print(text[:500])
    else:
        print("hello.html not found, skipping self-test")
