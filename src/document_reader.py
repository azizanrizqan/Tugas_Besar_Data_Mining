"""
Modul pembaca dokumen multi-format (.txt, .pdf, .docx, .doc) dan pemindai folder.

Mendukung deteksi magic bytes pada file berekstensi .doc agar aman membaca:
- File .doc biner asli (OLE2 / Word 97-2003) via Microsoft Word COM atau LibreOffice
- File .docx / RTF / HTML / teks biasa yang diberi ekstensi .doc
"""

from html.parser import HTMLParser
import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

from docx import Document
from pypdf import PdfReader

try:
    from striprtf.striprtf import rtf_to_text
except ImportError:
    rtf_to_text = None

ALLOWED_EXTENSIONS = {".txt", ".pdf", ".docx", ".doc"}


class _HTMLTextExtractor(HTMLParser):
    """Ekstraktor teks sederhana dari HTML memakai pustaka standar Python."""

    def __init__(self) -> None:
        super().__init__()
        self._skip = False
        self._parts: list[str] = []

    def handle_starttag(self, tag: str, attrs) -> None:
        if tag.lower() in {"script", "style", "head"}:
            self._skip = True
        elif tag.lower() in {"p", "br", "div", "li", "tr", "h1", "h2", "h3", "h4"}:
            self._parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() in {"script", "style", "head"}:
            self._skip = False

    def handle_data(self, data: str) -> None:
        if not self._skip and data.strip():
            self._parts.append(data.strip() + " ")

    def get_text(self) -> str:
        raw = "".join(self._parts)
        return re.sub(r"\n{3,}", "\n\n", raw).strip()


def clean_extracted_text(text: str) -> str:
    """Membersihkan karakter kontrol yang sering muncul dari PDF atau Word."""
    text = text.replace("\r\n", "\n").replace("\r", "\n").replace("\x07", " ")
    text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", text)
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def detect_actual_format(path: Path) -> str:
    """Mendeteksi format asli file berdasarkan header byte (magic bytes)."""
    try:
        with path.open("rb") as f:
            head = f.read(64)
    except OSError:
        return "error"

    if head.startswith(b"%PDF-"):
        return "pdf"
    if head.startswith(b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"):
        return "doc_ole2"
    if head.startswith(b"PK\x03\x04"):
        return "docx"
    stripped = head.lstrip()
    if stripped.startswith(b"{\\rtf"):
        return "rtf"
    lower_head = stripped.lower()
    if b"<html" in lower_head or b"<!doctype html" in lower_head:
        return "html"
    return "txt"


def read_txt(path: Path) -> str:
    data = path.read_bytes()
    for enc in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
        try:
            return clean_extracted_text(data.decode(enc))
        except UnicodeDecodeError:
            continue
    return clean_extracted_text(data.decode("utf-8", errors="replace"))


def read_pdf(path: Path) -> str:
    reader = PdfReader(str(path))
    if reader.is_encrypted:
        try:
            reader.decrypt("")
        except Exception as exc:
            raise RuntimeError(f"PDF terkunci password: {exc}") from exc
    pages = [page.extract_text() or "" for page in reader.pages]
    return clean_extracted_text("\n".join(pages))


def read_docx(path: Path) -> str:
    doc = Document(str(path))
    parts: list[str] = []
    for p in doc.paragraphs:
        if p.text.strip():
            parts.append(p.text.strip())
    for table in doc.tables:
        for row in table.rows:
            row_text = " | ".join(cell.text.strip() for cell in row.cells if cell.text.strip())
            if row_text:
                parts.append(row_text)
    return clean_extracted_text("\n".join(parts))


def read_rtf(path: Path) -> str:
    raw = path.read_bytes().decode("cp1252", errors="replace")
    if rtf_to_text is not None:
        return clean_extracted_text(rtf_to_text(raw))
    text = re.sub(r"\{\\[^{}]*\}", " ", raw)
    text = re.sub(r"\\[a-z]+-?\d* ?", " ", text)
    text = text.replace("{", " ").replace("}", " ")
    return clean_extracted_text(text)


def read_html(path: Path) -> str:
    raw = read_txt(path)
    parser = _HTMLTextExtractor()
    parser.feed(raw)
    return clean_extracted_text(parser.get_text())


def _find_soffice() -> str | None:
    soffice = shutil.which("soffice")
    if soffice:
        return soffice
    win_default = Path(r"C:\Program Files\LibreOffice\program\soffice.exe")
    return str(win_default) if win_default.exists() else None


def _read_doc_ole2_via_libreoffice(path: Path) -> str:
    soffice = _find_soffice()
    if not soffice:
        raise RuntimeError(
            "Microsoft Word COM maupun LibreOffice tidak tersedia untuk membaca .doc biner."
        )
    with tempfile.TemporaryDirectory() as tmpdir:
        subprocess.run(
            [soffice, "--headless", "--convert-to", "txt:Text", "--outdir", tmpdir, str(path)],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        out_txt = Path(tmpdir) / f"{path.stem}.txt"
        if not out_txt.exists():
            raise RuntimeError("Konversi LibreOffice tidak menghasilkan file teks.")
        return read_txt(out_txt)


def _read_doc_ole2_with_word(path: Path, word_app) -> str:
    doc = word_app.Documents.Open(
        str(path.resolve()),
        ConfirmConversions=False,
        ReadOnly=True,
        AddToRecentFiles=False,
    )
    try:
        text = doc.Content.Text
    finally:
        doc.Close(False)
    return clean_extracted_text(text)


def list_documents(
    root_dir: Path,
    selected_folder: str | None = None,
    allowed_exts: set[str] | None = None,
) -> list[dict]:
    """Memindai file korpus secara rekursif pada folder utama / subfolder anggota."""
    if not root_dir.exists() or not root_dir.is_dir():
        return []

    exts = {e.lower() for e in (allowed_exts or ALLOWED_EXTENSIONS)}
    target_dir = (
        root_dir
        if not selected_folder or selected_folder == "Semua Folder"
        else root_dir / selected_folder
    )
    if not target_dir.exists():
        return []

    entries: list[dict] = []
    for path in sorted(target_dir.rglob("*"), key=lambda p: str(p).lower()):
        if not path.is_file() or path.name.startswith("~$"):
            continue
        ext = path.suffix.lower()
        if ext not in exts:
            continue

        rel_path = path.relative_to(root_dir)
        folder_label = rel_path.parts[0] if len(rel_path.parts) > 1 else "(root)"
        stat = path.stat()

        entries.append(
            {
                "path": path,
                "rel_path": str(rel_path).replace("\\", "/"),
                "filename": path.name,
                "folder": folder_label,
                "ext": ext,
                "size_bytes": stat.st_size,
                "size_kb": round(stat.st_size / 1024, 2),
                "mtime": stat.st_mtime,
            }
        )

    return entries


def list_member_subfolders(root_dir: Path) -> list[str]:
    """Mengembalikan daftar nama subfolder tingkat pertama di dalam folder korpus."""
    if not root_dir.exists() or not root_dir.is_dir():
        return []
    return sorted(p.name for p in root_dir.iterdir() if p.is_dir())


def _load_cache(cache_path: Path | None) -> dict:
    if cache_path is None or not cache_path.exists():
        return {}
    try:
        return json.loads(cache_path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _save_cache(cache_path: Path | None, cache_data: dict) -> None:
    if cache_path is None:
        return
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    cache_path.write_text(json.dumps(cache_data, ensure_ascii=False), encoding="utf-8")


def _extract_non_ole2(path: Path, actual_fmt: str) -> str:
    if actual_fmt == "pdf":
        return read_pdf(path)
    if actual_fmt == "docx":
        return read_docx(path)
    if actual_fmt == "rtf":
        return read_rtf(path)
    if actual_fmt == "html":
        return read_html(path)
    if actual_fmt == "txt":
        return read_txt(path)
    raise RuntimeError(f"Format file tidak dikenali: {actual_fmt}")


def read_single_document(path: Path) -> dict:
    """Membaca satu file dokumen tertentu sesuai format aslinya."""
    actual_fmt = detect_actual_format(path)
    if actual_fmt == "doc_ole2":
        word = None
        pythoncom = None
        try:
            import pythoncom as _pythoncom  # type: ignore
            import win32com.client  # type: ignore

            pythoncom = _pythoncom
            pythoncom.CoInitialize()
            word = win32com.client.DispatchEx("Word.Application")
            word.Visible = False
            word.DisplayAlerts = 0
            text = _read_doc_ole2_with_word(path, word)
        except Exception:
            text = _read_doc_ole2_via_libreoffice(path)
        finally:
            if word is not None:
                try:
                    word.Quit()
                except Exception:
                    pass
            if pythoncom is not None:
                try:
                    pythoncom.CoUninitialize()
                except Exception:
                    pass
        return {"text": text, "actual_format": actual_fmt, "status": "OK" if text else "Kosong"}

    text = _extract_non_ole2(path, actual_fmt)
    return {"text": text, "actual_format": actual_fmt, "status": "OK" if text else "Kosong"}


def read_documents_batch(
    file_entries: list[dict],
    cache_path: Path | None = None,
    use_cache: bool = True,
) -> list[dict]:
    """
    Membaca banyak dokumen sekaligus.
    File .doc biner (OLE2) yang belum ter-cache diproses dalam SATU sesi Microsoft Word COM
    agar jauh lebih cepat.
    """
    cache_data = _load_cache(cache_path) if use_cache else {}
    cache_dirty = False
    results: list[dict] = []
    pending_ole2: list[tuple[int, dict]] = []

    for idx, entry in enumerate(file_entries):
        path: Path = entry["path"]
        cache_key = str(path.resolve())
        cached = cache_data.get(cache_key)

        if (
            use_cache
            and cached
            and cached.get("size_bytes") == entry["size_bytes"]
            and cached.get("mtime") == entry["mtime"]
        ):
            results.append(
                {
                    **entry,
                    "actual_format": cached["actual_format"],
                    "text": cached["text"],
                    "status": cached["status"],
                    "error": cached.get("error", ""),
                }
            )
            continue

        actual_fmt = detect_actual_format(path)
        if actual_fmt == "doc_ole2":
            results.append(
                {
                    **entry,
                    "actual_format": actual_fmt,
                    "text": "",
                    "status": "Pending",
                    "error": "",
                }
            )
            pending_ole2.append((idx, entry))
            continue

        try:
            text = _extract_non_ole2(path, actual_fmt)
            status = "OK" if text else "Kosong (cek apakah PDF hasil scan)"
            error = ""
        except Exception as exc:
            text = ""
            status = "Gagal"
            error = str(exc)

        results.append(
            {
                **entry,
                "actual_format": actual_fmt,
                "text": text,
                "status": status,
                "error": error,
            }
        )

        if use_cache:
            cache_data[cache_key] = {
                "size_bytes": entry["size_bytes"],
                "mtime": entry["mtime"],
                "actual_format": actual_fmt,
                "text": text,
                "status": status,
                "error": error,
            }
            cache_dirty = True

    if pending_ole2:
        word = None
        pythoncom = None
        word_ready = False
        try:
            import pythoncom as _pythoncom  # type: ignore
            import win32com.client  # type: ignore

            pythoncom = _pythoncom
            pythoncom.CoInitialize()
            word = win32com.client.DispatchEx("Word.Application")
            word.Visible = False
            word.DisplayAlerts = 0
            word_ready = True
        except Exception:
            word_ready = False

        try:
            for idx, entry in pending_ole2:
                path = entry["path"]
                try:
                    if word_ready and word is not None:
                        text = _read_doc_ole2_with_word(path, word)
                    else:
                        text = _read_doc_ole2_via_libreoffice(path)
                    status = "OK" if text else "Kosong"
                    error = ""
                except Exception as exc:
                    text = ""
                    status = "Gagal"
                    error = str(exc)

                results[idx]["text"] = text
                results[idx]["status"] = status
                results[idx]["error"] = error

                if use_cache:
                    cache_data[str(path.resolve())] = {
                        "size_bytes": entry["size_bytes"],
                        "mtime": entry["mtime"],
                        "actual_format": "doc_ole2",
                        "text": text,
                        "status": status,
                        "error": error,
                    }
                    cache_dirty = True
        finally:
            if word is not None:
                try:
                    word.Quit()
                except Exception:
                    pass
            if pythoncom is not None:
                try:
                    pythoncom.CoUninitialize()
                except Exception:
                    pass

    if use_cache and cache_dirty:
        _save_cache(cache_path, cache_data)

    return results