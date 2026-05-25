import fitz  # PyMuPDF
from docx import Document
import os

def load_pdf(path: str) -> dict:
    doc = fitz.open(path)
    text = ""
    for page in doc:
        text += page.get_text()
    doc.close()
    return {
        "source": path,
        "source_type": "pdf",
        "title": os.path.basename(path),
        "content": text,
    }

def load_docx(path: str) -> dict:
    doc = Document(path)
    text = "\n".join(p.text for p in doc.paragraphs if p.text.strip())
    return {
        "source": path,
        "source_type": "docx",
        "title": os.path.basename(path),
        "content": text,
    }

def load_txt(path: str) -> dict:
    with open(path, "r", encoding="utf-8", errors="ignore") as f:
        text = f.read()
    return {
        "source": path,
        "source_type": "txt",
        "title": os.path.basename(path),
        "content": text,
    }

def load_document(path: str) -> dict:
    ext = os.path.splitext(path)[1].lower()
    if ext == ".pdf":
        return load_pdf(path)
    elif ext == ".docx":
        return load_docx(path)
    else:
        return load_txt(path)
