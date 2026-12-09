from pathlib import Path
from pypdf import PdfReader

def extract_pdf(path: str | Path) -> list[str]:

    reader = PdfReader(str(path)) # pypdf 只认 str 路径，Path 对象要转一下
    pages: list[str] = [] # 存储每页的文本

    for page in reader.pages: # 遍历每页

        pages.append(page.extract_text() or "") # 提取文本，如果没有文本则添加空字符串

    return pages
