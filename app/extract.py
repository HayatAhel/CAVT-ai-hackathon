"""Reads text from an uploaded PDF / Word / text file. No OCR: a scan returns empty text and is reported as unreadable."""
import io

ALLOWED = {".pdf", ".docx", ".txt"}
MAX_BYTES = 5 * 1024 * 1024


def sniff_ok(ext: str, raw: bytes) -> bool:
    """The file's first bytes must match its extension (the extension alone proves nothing)."""
    if ext == ".pdf": return raw[:5] == b"%PDF-"
    if ext == ".docx": return raw[:2] == b"PK"
    return b"\x00" not in raw[:4096]


def extract_text(ext: str, raw: bytes) -> str:
    if ext == ".pdf":
        import pdfplumber
        with pdfplumber.open(io.BytesIO(raw)) as pdf:
            return "\n".join((p.extract_text() or "") for p in pdf.pages[:30])
    if ext == ".docx":
        import docx
        d = docx.Document(io.BytesIO(raw))
        return "\n".join(p.text for p in d.paragraphs)
    return raw.decode("utf-8", errors="replace")
