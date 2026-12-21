import csv
import html
import re
import shutil
import subprocess
import time
from pathlib import Path

import requests
from docx import Document
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

# ================= PENGATURAN UTAMA =================
# Pilih sumber non-berita: "jurnal" (OpenAlex) atau "wikipedia" (Wikipedia ID)
SUMBER = "jurnal"

# Topik pencarian (ubah jika ingin tema lain, mis. "kesehatan", "pendidikan", "ekonomi")
TOPIK = "akuntansi"
TOTAL_DOKUMEN = 100

# Otomatis mengarah ke folder root proyek (satu tingkat di atas data_sumber/)
BASE_DIR = Path(__file__).resolve().parent.parent
OUTPUT_DIR = BASE_DIR / "dokumen" / "152024077_zulfadli"
META_CSV_OUT = BASE_DIR / "data_sumber" / "daftar_jurnal_zulfadli.csv"

# Komposisi: 40 .txt, 30 .pdf, 20 .docx, 10 .doc
BATAS_TXT = 40
BATAS_PDF = 70   # 41..70  -> 30 pdf
BATAS_DOCX = 90  # 71..90  -> 20 docx
                 # 91..100 -> 10 doc

HEADERS = {
    "User-Agent": "TubesTBI-ITENAS-Kelompok2/1.0 (mailto:azizanrizqan.ar@gmail.com)"
}
# ====================================================


def strip_control_chars(text: str) -> str:
    return re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", str(text))


def clean_filename(text: str, max_len: int = 55) -> str:
    text = re.sub(r'[\\/*?:"<>|\r\n\t]', "", str(text))
    text = re.sub(r"\s+", "_", text.strip())
    return text[:max_len].strip(" ._") or "dokumen"


def normalize_for_pdf(text: str) -> str:
    text = strip_control_chars(text)
    replacements = {
        "\u2018": "'", "\u2019": "'",
        "\u201c": '"', "\u201d": '"',
        "\u2013": "-", "\u2014": "-",
        "\u2026": "...", "\xa0": " ",
    }
    for src, dst in replacements.items():
        text = text.replace(src, dst)
    # Font standar Helvetica ReportLab hanya mendukung Latin-1
    return text.encode("latin-1", errors="ignore").decode("latin-1")


def reconstruct_abstract(inv_index: dict | None) -> str:
    if not inv_index:
        return ""
    all_positions = [
        pos for positions in inv_index.values() for pos in (positions or [])
    ]
    if not all_positions:
        return ""
    words = [""] * (max(all_positions) + 1)
    for word, positions in inv_index.items():
        for pos in positions or []:
            if isinstance(pos, int) and pos >= 0:
                words[pos] = word
    return " ".join(w for w in words if w).strip()


def fetch_jurnal_openalex(topik: str, target: int) -> list[dict]:
    """Ambil artikel jurnal ilmiah berbahasa Indonesia dari OpenAlex API."""
    items: list[dict] = []
    seen_titles: set[str] = set()
    page = 1

    while len(items) < target and page <= 15:
        params = {
            "filter": "language:id,has_abstract:true,type:article",
            "search": topik,
            "per-page": 100,
            "page": page,
        }
        resp = requests.get(
            "https://api.openalex.org/works",
            params=params,
            headers=HEADERS,
            timeout=30,
        )
        resp.raise_for_status()
        results = resp.json().get("results", [])
        if not results:
            break

        for work in results:
            judul = re.sub(
                r"\s+", " ", strip_control_chars(work.get("title") or "")
            ).strip()
            abstrak = re.sub(
                r"\s+",
                " ",
                strip_control_chars(
                    reconstruct_abstract(work.get("abstract_inverted_index"))
                ),
            ).strip()

            if not judul or len(abstrak) < 350:
                continue
            if judul.lower() in seen_titles:
                continue
            seen_titles.add(judul.lower())

            authors = [
                (a.get("author") or {}).get("display_name", "")
                for a in (work.get("authorships") or [])[:4]
            ]
            penulis = ", ".join(a for a in authors if a) or "-"
            sumber_jurnal = (
                (work.get("primary_location") or {}).get("source") or {}
            ).get("display_name") or "Jurnal Ilmiah Indonesia"
            tahun = work.get("publication_year") or "-"
            link = work.get("doi") or work.get("id") or "-"

            isi_lengkap = (
                f"Judul: {judul}\n"
                f"Penulis: {penulis}\n"
                f"Publikasi: {sumber_jurnal} ({tahun})\n"
                f"Tautan: {link}\n\n"
                f"Abstrak:\n{abstrak}"
            )
            items.append(
                {
                    "judul": judul,
                    "sumber": sumber_jurnal,
                    "tahun": str(tahun),
                    "link": link,
                    "isi": isi_lengkap,
                }
            )
            if len(items) >= target:
                break

        page += 1
        time.sleep(0.2)

    return items


def fetch_wikipedia_id(topik: str, target: int) -> list[dict]:
    """Ambil artikel penuh berbahasa Indonesia dari Wikipedia ID API."""
    items: list[dict] = []
    seen_titles: set[str] = set()
    offset = 0

    while len(items) < target and offset < 500:
        search_params = {
            "action": "query",
            "list": "search",
            "srsearch": topik,
            "srnamespace": 0,
            "srlimit": 50,
            "sroffset": offset,
            "format": "json",
        }
        r = requests.get(
            "https://id.wikipedia.org/w/api.php",
            params=search_params,
            headers=HEADERS,
            timeout=30,
        )
        r.raise_for_status()
        hits = r.json().get("query", {}).get("search", [])
        if not hits:
            break

        pageids = [str(h["pageid"]) for h in hits]
        extract_params = {
            "action": "query",
            "prop": "extracts|info",
            "inprop": "url",
            "explaintext": 1,
            "pageids": "|".join(pageids),
            "format": "json",
        }
        r2 = requests.get(
            "https://id.wikipedia.org/w/api.php",
            params=extract_params,
            headers=HEADERS,
            timeout=30,
        )
        r2.raise_for_status()
        pages = r2.json().get("query", {}).get("pages", {})

        for pid in pageids:
            page_data = pages.get(pid, {})
            judul = strip_control_chars(page_data.get("title") or "").strip()
            teks = strip_control_chars(page_data.get("extract") or "").strip()
            teks = re.sub(r"\n=+\s*(.*?)\s*=+\n", r"\n\n\1\n", teks)

            if not judul or len(teks) < 600:
                continue
            if judul.lower() in seen_titles:
                continue
            seen_titles.add(judul.lower())

            link = page_data.get("fullurl") or f"https://id.wikipedia.org/?curid={pid}"
            isi_lengkap = (
                f"Judul: {judul}\n"
                f"Sumber: Wikipedia Bahasa Indonesia\n"
                f"Tautan: {link}\n\n"
                f"{teks}"
            )
            items.append(
                {
                    "judul": judul,
                    "sumber": "Wikipedia Bahasa Indonesia",
                    "tahun": "2026",
                    "link": link,
                    "isi": isi_lengkap,
                }
            )
            if len(items) >= target:
                break

        offset += 50
        time.sleep(0.2)

    return items


def save_txt(path: Path, isi: str) -> None:
    path.write_text(isi, encoding="utf-8")


def save_docx(path: Path, judul: str, isi: str) -> None:
    doc = Document()
    doc.add_heading(judul, level=1)
    for paragraf in isi.splitlines():
        paragraf = paragraf.strip()
        if paragraf:
            doc.add_paragraph(paragraf)
    doc.save(path)


def save_pdf(path: Path, judul: str, isi: str) -> None:
    styles = getSampleStyleSheet()
    pdf = SimpleDocTemplate(str(path), pagesize=A4)
    story = [
        Paragraph(html.escape(normalize_for_pdf(judul)), styles["Heading1"]),
        Spacer(1, 10),
    ]
    for paragraf in isi.splitlines():
        paragraf = paragraf.strip()
        if paragraf:
            story.append(
                Paragraph(html.escape(normalize_for_pdf(paragraf)), styles["BodyText"])
            )
            story.append(Spacer(1, 6))
    pdf.build(story)


def try_convert_to_doc(docx_targets: list[Path]) -> tuple[dict[Path, Path], str]:
    """Konversi file .docx terpilih menjadi .doc biner asli via Word COM atau LibreOffice."""
    converted: dict[Path, Path] = {}
    if not docx_targets:
        return converted, "none"

    word = None
    try:
        import win32com.client  # type: ignore

        word = win32com.client.DispatchEx("Word.Application")
        word.Visible = False
        word.DisplayAlerts = 0
        for src in docx_targets:
            dst = src.with_suffix(".doc")
            doc = word.Documents.Open(str(src.resolve()))
            doc.SaveAs(str(dst.resolve()), FileFormat=0)  # 0 = Word 97-2003 (.doc)
            doc.Close(False)
            if dst.exists() and dst.stat().st_size > 0:
                src.unlink()
                converted[src] = dst
        return converted, "Microsoft Word (COM)"
    except Exception:
        pass
    finally:
        if word is not None:
            try:
                word.Quit()
            except Exception:
                pass

    soffice = shutil.which("soffice") or r"C:\Program Files\LibreOffice\program\soffice.exe"
    if Path(soffice).exists():
        try:
            for src in docx_targets:
                dst = src.with_suffix(".doc")
                subprocess.run(
                    [
                        soffice,
                        "--headless",
                        "--convert-to",
                        "doc",
                        "--outdir",
                        str(src.parent),
                        str(src),
                    ],
                    check=True,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
                if dst.exists() and dst.stat().st_size > 0:
                    src.unlink()
                    converted[src] = dst
            return converted, "LibreOffice"
        except Exception:
            pass

    return converted, "gagal (dibiarkan .docx)"


def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    META_CSV_OUT.parent.mkdir(parents=True, exist_ok=True)

    print(
        f"Mengambil {TOTAL_DOKUMEN} dokumen dari sumber '{SUMBER}' (topik: '{TOPIK}')..."
    )
    if SUMBER == "jurnal":
        docs = fetch_jurnal_openalex(TOPIK, TOTAL_DOKUMEN)
        prefix = "jurnal"
    elif SUMBER == "wikipedia":
        docs = fetch_wikipedia_id(TOPIK, TOTAL_DOKUMEN)
        prefix = "artikel"
    else:
        raise ValueError("SUMBER harus 'jurnal' atau 'wikipedia'.")

    if len(docs) < TOTAL_DOKUMEN:
        raise RuntimeError(
            f"Hanya terkumpul {len(docs)} dokumen. Coba ganti kata kunci TOPIK."
        )

    records = []
    pending_doc: list[Path] = []

    for i, item in enumerate(docs, start=1):
        base_name = f"{prefix}_{i:03d}_{clean_filename(item['judul'])}"
        if i <= BATAS_TXT:
            path = OUTPUT_DIR / f"{base_name}.txt"
            save_txt(path, item["isi"])
            fmt = "txt"
        elif i <= BATAS_PDF:
            path = OUTPUT_DIR / f"{base_name}.pdf"
            save_pdf(path, item["judul"], item["isi"])
            fmt = "pdf"
        elif i <= BATAS_DOCX:
            path = OUTPUT_DIR / f"{base_name}.docx"
            save_docx(path, item["judul"], item["isi"])
            fmt = "docx"
        else:
            path = OUTPUT_DIR / f"{base_name}.docx"
            save_docx(path, item["judul"], item["isi"])
            pending_doc.append(path)
            fmt = "docx"

        records.append(
            {
                "no": i,
                "path": path,
                "format": fmt,
                "judul": item["judul"],
                "sumber": item["sumber"],
                "tahun": item["tahun"],
                "link": item["link"],
            }
        )

    converted_map, method = try_convert_to_doc(pending_doc)
    for rec in records:
        if rec["path"] in converted_map:
            rec["path"] = converted_map[rec["path"]]
            rec["format"] = "doc"

    with META_CSV_OUT.open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=["no", "nama_file", "format", "judul", "sumber", "tahun", "link"],
        )
        writer.writeheader()
        for rec in records:
            writer.writerow(
                {
                    "no": rec["no"],
                    "nama_file": rec["path"].name,
                    "format": rec["format"],
                    "judul": rec["judul"],
                    "sumber": rec["sumber"],
                    "tahun": rec["tahun"],
                    "link": rec["link"],
                }
            )

    print(f"Selesai! {len(records)} dokumen tersimpan di: {OUTPUT_DIR}")
    print(
        f"Konversi 10 file .doc: {len(converted_map)}/{len(pending_doc)} berhasil ({method})"
    )
    print(f"Rekap metadata: {META_CSV_OUT}")


if __name__ == "__main__":
    main()