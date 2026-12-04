"""Resume text extraction and page rendering (pure-pip dependencies: pypdfium2 + Pillow)."""
from __future__ import annotations

import io
import pathlib
import re
import threading
import zipfile

_PDFIUM = threading.Lock()  # pdfium is not thread-safe: serialise every call


def text_of(path: pathlib.Path) -> str:
    with _PDFIUM:
        return _text_of(path)


def _text_of(path: pathlib.Path) -> str:
    ext = path.suffix.lower()
    try:
        if ext == ".pdf":
            import pypdfium2 as pdfium
            pdf = pdfium.PdfDocument(str(path))
            return "\n".join(pdf[i].get_textpage().get_text_range() for i in range(min(len(pdf), 8)))
        if ext == ".docx":
            with zipfile.ZipFile(path) as z:
                xml = z.read("word/document.xml").decode("utf8", "ignore")
            xml = re.sub(r"</w:p>", "\n", xml)
            return re.sub(r"<[^>]+>", "", xml)
        if ext in (".txt", ".md"):
            return path.read_text(errors="ignore")
    except Exception:
        return ""
    return ""  # images / unsupported: no text (the reviewer still sees the file)


def page_count(path: pathlib.Path) -> int:
    with _PDFIUM:
        return _page_count(path)


def _page_count(path: pathlib.Path) -> int:
    if path.suffix.lower() == ".pdf":
        try:
            import pypdfium2 as pdfium
            return min(len(pdfium.PdfDocument(str(path))), 8)
        except Exception:
            return 0
    return 1 if path.suffix.lower() in (".png", ".jpg", ".jpeg") else 0


def render_page(path: pathlib.Path, n: int, cache_dir: pathlib.Path) -> bytes | None:
    """Return page n (0-based) as JPEG bytes, cached on disk."""
    cache_dir.mkdir(parents=True, exist_ok=True)
    out = cache_dir / f"{path.stem}-{n}.jpg"
    if out.exists():
        return out.read_bytes()
    ext = path.suffix.lower()
    if ext in (".png", ".jpg", ".jpeg"):
        return path.read_bytes() if n == 0 else None
    if ext != ".pdf":
        return None
    import pypdfium2 as pdfium
    with _PDFIUM:
        pdf = pdfium.PdfDocument(str(path))
        if n >= len(pdf):
            return None
        img = pdf[n].render(scale=1.6).to_pil().convert("RGB")
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=82)
    out.write_bytes(buf.getvalue())
    return buf.getvalue()
