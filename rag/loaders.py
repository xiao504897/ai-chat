from pathlib import Path
from pypdf import PdfReader

def extract_pdf(path: str | Path) -> list[str]:

    reader = PdfReader(str(path))
    pages: list[str] = []

    for page in reader.pages:

        pages.append(page.extract_text() or "")

    return pages
