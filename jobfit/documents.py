"""Turn uploaded documents into plain text. Everything happens in memory; nothing is stored."""

from __future__ import annotations

import html
import io
import re
import zipfile

MAX_BYTES = 8 * 1024 * 1024


class DocumentError(ValueError):
    pass


def _pdf_text(data: bytes) -> str:
    try:
        from pypdf import PdfReader
    except ImportError as e:  # pragma: no cover - dependency is in requirements.txt
        raise DocumentError("PDF support needs the 'pypdf' package (pip install pypdf).") from e
    try:
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted:
            try:
                reader.decrypt("")
            except Exception as e:
                raise DocumentError("This PDF is password protected.") from e
        pages = [(p.extract_text() or "") for p in reader.pages[:30]]
    except DocumentError:
        raise
    except Exception as e:
        raise DocumentError(f"Could not read this PDF ({type(e).__name__}).") from e
    text = "\n".join(pages)
    if len(text.strip()) < 40:
        raise DocumentError("This PDF has no extractable text (it may be a scanned image). "
                            "Try exporting it again as a text PDF or paste the text instead.")
    return text


def _docx_text(data: bytes) -> str:
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            xml = z.read("word/document.xml").decode("utf-8", errors="replace")
    except Exception as e:
        raise DocumentError("Could not read this Word document (.docx expected).") from e
    xml = re.sub(r"<w:tab[^>]*/>", "\t", xml)
    xml = re.sub(r"<w:br[^>]*/>", "\n", xml)
    xml = re.sub(r"</w:p>", "\n", xml)
    text = re.sub(r"<[^>]+>", "", xml)
    return html.unescape(text)


def read_document(filename: str, data: bytes) -> str:
    if len(data) > MAX_BYTES:
        raise DocumentError("File is larger than 8 MB.")
    name = (filename or "").lower()
    if name.endswith(".pdf") or data[:5] == b"%PDF-":
        text = _pdf_text(data)
    elif name.endswith(".docx"):
        text = _docx_text(data)
    elif name.endswith((".txt", ".md", ".text", ".csv")) or not name:
        text = data.decode("utf-8", errors="replace")
    elif name.endswith(".doc"):
        raise DocumentError("Legacy .doc files are not supported - please save as .docx or PDF.")
    else:
        raise DocumentError("Unsupported file type. Use PDF, DOCX or TXT.")
    text = text.replace("\x00", " ")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()
