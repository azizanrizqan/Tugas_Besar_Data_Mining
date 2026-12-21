"""
Aplikasi Web Flask — Sistem Temu Balik Dokumen (IFB-307)
Kelompok 2 — Institut Teknologi Nasional (ITENAS) Bandung
Metode: Porter Stemmer Bahasa Indonesia (Tala, 2003) + Okapi BM25
"""

from collections import Counter
import csv
import io
from pathlib import Path
import re
import threading
from urllib.parse import urlencode

from flask import Flask, Response, redirect, render_template, request, url_for

from src.document_reader import (
    ALLOWED_EXTENSIONS,
    list_documents,
    list_member_subfolders,
    read_documents_batch,
)
from src.preprocessing import (
    load_stopwords,
    preprocess_text,
    summarize_stem_transformations,
)
from src.retrieval import BM25Retriever

BASE_DIR = Path(__file__).resolve().parent
DEFAULT_CORPUS_DIR = BASE_DIR / "dokumen"
CACHE_FILE = BASE_DIR / ".cache" / "extracted_cache.json"
ALL_EXTS_SORTED = sorted(ALLOWED_EXTENSIONS)
VALID_TABS = {"files", "prep", "stems", "search", "info"}
DEFAULT_QUERY = "sistem informasi"

app = Flask(__name__)

# Cache korpus di memori agar tidak membaca ulang seluruh file tiap buka tab/pencarian
_CORPUS_CACHE: dict[tuple, dict] = {}
_CORPUS_LOCK = threading.Lock()


@app.template_filter("num_id")
def format_num_id(value) -> str:
    """Format ribuan memakai titik (gaya Indonesia)."""
    try:
        return f"{int(value):,}".replace(",", ".")
    except (TypeError, ValueError):
        return str(value)


def _safe_int(raw: str | None, default: int, min_v: int, max_v: int) -> int:
    try:
        val = int(raw) if raw is not None else default
    except ValueError:
        val = default
    return max(min_v, min(max_v, val))


def _safe_float(raw: str | None, default: float, min_v: float, max_v: float) -> float:
    try:
        val = float(raw) if raw is not None else default
    except ValueError:
        val = default
    return max(min_v, min(max_v, val))


def _safe_filename(name: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "_", name).strip("._")
    return cleaned or "data"


def _csv_response(headers: list[str], rows: list[list], filename: str) -> Response:
    """Menghasilkan unduhan CSV UTF-8 BOM agar rapi saat dibuka di Microsoft Excel."""
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(headers)
    writer.writerows(rows)
    payload = buf.getvalue().encode("utf-8-sig")
    safe_name = _safe_filename(filename)
    return Response(
        payload,
        mimetype="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{safe_name}"'},
    )


def _get_corpus(
    root_dir: Path, selected_folder: str, exts: list[str]
) -> dict:
    """Memuat, membaca file, dan menjalankan preprocessing dengan cache di memori."""
    cache_key = (str(root_dir.resolve()), selected_folder, tuple(sorted(exts)))
    with _CORPUS_LOCK:
        cached = _CORPUS_CACHE.get(cache_key)
        if cached is not None:
            return cached

        stopwords = load_stopwords()
        file_entries = list_documents(root_dir, selected_folder, set(exts))
        raw_docs = read_documents_batch(
            file_entries,
            cache_path=CACHE_FILE,
            use_cache=True,
        )

        processed_docs = []
        failed_docs = []
        for item in raw_docs:
            if item["text"]:
                prep = preprocess_text(item["text"], stopwords=stopwords)
                processed_docs.append({**item, "prep": prep})
            else:
                failed_docs.append(item)

        data = {
            "all_files": raw_docs,
            "docs": processed_docs,
            "failed": failed_docs,
            "stopwords": stopwords,
            "stopwords_count": len(stopwords),
        }
        _CORPUS_CACHE[cache_key] = data
        return data


def _find_doc(docs: list[dict], rel_path: str) -> dict | None:
    if not docs:
        return None
    if rel_path:
        for d in docs:
            if d["rel_path"] == rel_path:
                return d
    return docs[0]


def _parse_state(args) -> dict:
    tab = args.get("tab", "files")
    if tab not in VALID_TABS:
        tab = "files"

    raw_folder_path = args.get("folder_path", str(DEFAULT_CORPUS_DIR))
    folder_path = raw_folder_path.strip().strip('"') or str(DEFAULT_CORPUS_DIR)

    filter_submitted = args.get("filter_submitted") == "1"
    if filter_submitted:
        exts = [e.lower() for e in args.getlist("exts") if e.lower() in ALLOWED_EXTENSIONS]
    else:
        exts = list(ALL_EXTS_SORTED)

    folder = args.get("folder", "Semua Folder")
    k1 = round(_safe_float(args.get("k1"), 1.5, 0.5, 3.0), 2)
    b = round(_safe_float(args.get("b"), 0.75, 0.0, 1.0), 2)
    limit = _safe_int(args.get("limit"), 150, 50, 5000)

    only_changed_flag = args.get("only_changed_flag") == "1"
    only_changed = (args.get("only_changed") == "1") if only_changed_flag else True

    query = args.get("query", DEFAULT_QUERY) if "query" in args else DEFAULT_QUERY
    only_nonzero = args.get("only_nonzero") == "1"

    return {
        "tab": tab,
        "folder_path": folder_path,
        "folder": folder,
        "exts": sorted(set(exts)),
        "k1": k1,
        "b": b,
        "read_doc": args.get("read_doc", ""),
        "prep_doc": args.get("prep_doc", ""),
        "limit": limit,
        "stem_doc": args.get("stem_doc", ""),
        "only_changed_flag": only_changed_flag,
        "only_changed": only_changed,
        "query": query,
        "only_nonzero": only_nonzero,
        "bm25_doc": args.get("bm25_doc", ""),
    }


def _build_query_url(endpoint: str, state: dict) -> str:
    params: list[tuple[str, str]] = [
        ("tab", state["tab"]),
        ("filter_submitted", "1"),
        ("folder_path", state["folder_path"]),
        ("folder", state["folder"]),
        ("k1", str(state["k1"])),
        ("b", str(state["b"])),
        ("limit", str(state["limit"])),
        ("query", state["query"]),
    ]
    for e in state["exts"]:
        params.append(("exts", e))
    if state["read_doc"]:
        params.append(("read_doc", state["read_doc"]))
    if state["prep_doc"]:
        params.append(("prep_doc", state["prep_doc"]))
    if state["stem_doc"]:
        params.append(("stem_doc", state["stem_doc"]))
    if state["only_changed_flag"]:
        params.append(("only_changed_flag", "1"))
        if state["only_changed"]:
            params.append(("only_changed", "1"))
    if state["only_nonzero"]:
        params.append(("only_nonzero", "1"))
    if state["bm25_doc"]:
        params.append(("bm25_doc", state["bm25_doc"]))
    return f"{url_for(endpoint)}?{urlencode(params, doseq=True)}"


@app.route("/", methods=["GET"])
def index():
    state = _parse_state(request.args)
    root_dir = Path(state["folder_path"])

    subfolders = ["Semua Folder"]
    if root_dir.exists() and root_dir.is_dir():
        subfolders.extend(list_member_subfolders(root_dir))
    if state["folder"] not in subfolders:
        state["folder"] = "Semua Folder"

    notice = None
    corpus = None
    if not root_dir.exists() or not root_dir.is_dir():
        notice = (
            "error",
            f"Folder korpus tidak ditemukan: {root_dir}. "
            "Pastikan folder dokumen/ ada di dalam Tugas_Besar/.",
        )
    elif not state["exts"]:
        notice = ("warning", "Pilih minimal satu ekstensi dokumen pada sidebar.")
    else:
        corpus = _get_corpus(root_dir, state["folder"], state["exts"])
        if not corpus["all_files"]:
            notice = (
                "warning",
                f"Belum ada dokumen berekstensi {', '.join(state['exts'])} di {root_dir}.",
            )

    all_files = corpus["all_files"] if corpus else []
    docs = corpus["docs"] if corpus else []
    failed_docs = corpus["failed"] if corpus else []
    stopwords_count = corpus["stopwords_count"] if corpus else 0

    ext_counts = Counter(f["ext"] for f in all_files)
    total_stems_corpus = sum(d["prep"]["total_stemmed"] for d in docs)
    avgdl_val = (total_stems_corpus / len(docs)) if docs else 0.0

    # --- Tab 1: Baca Dokumen ---
    sel_read = _find_doc(docs, state["read_doc"])
    if sel_read:
        state["read_doc"] = sel_read["rel_path"]

    # --- Tab 2: Preprocessing ---
    sel_prep = _find_doc(docs, state["prep_doc"])
    removed_top40 = []
    if sel_prep:
        state["prep_doc"] = sel_prep["rel_path"]
        removed_top40 = Counter(sel_prep["prep"]["removed_tokens"]).most_common(40)

    # --- Tab 3: Kata Dasar & Hasil Stemming ---
    sel_stem = _find_doc(docs, state["stem_doc"])
    stem_freq_rows = []
    stem_top15 = []
    stem_map_rows = []
    changed_count = 0
    corpus_summary_rows = []

    if sel_stem:
        state["stem_doc"] = sel_stem["rel_path"]
        sprep = sel_stem["prep"]
        total_s = sprep["total_stemmed"] or 1
        stem_freq_rows = [
            {
                "word": w,
                "count": c,
                "pct": round((c / total_s) * 100, 2),
            }
            for w, c in sprep["stem_counter"].most_common()
        ]
        max_freq = stem_freq_rows[0]["count"] if stem_freq_rows else 1
        stem_top15 = [
            {**r, "width": round((r["count"] / max_freq) * 100, 1)}
            for r in stem_freq_rows[:15]
        ]

        all_map_rows = summarize_stem_transformations(sprep["stem_records"])
        stem_map_rows = (
            [r for r in all_map_rows if r["status"] == "Berubah"]
            if state["only_changed"]
            else all_map_rows
        )
        changed_count = sum(1 for r in sprep["stem_records"] if r["berubah"])

    for idx_d, d in enumerate(docs, start=1):
        top5 = ", ".join(
            f"{w} ({c})" for w, c in d["prep"]["stem_counter"].most_common(5)
        )
        corpus_summary_rows.append(
            {
                "no": idx_d,
                "filename": d["filename"],
                "folder": d["folder"],
                "ext": d["ext"],
                "total_stems": d["prep"]["total_stemmed"],
                "unique_stems": d["prep"]["unique_stems"],
                "top5": top5,
            }
        )

    # --- Tab 4: Okapi BM25 ---
    query_prep = None
    bm25_output = None
    shown_results = []
    matched_docs_cnt = 0
    bm25_top15 = []
    picked_bm25 = None

    if docs:
        sw = corpus["stopwords"] if corpus else load_stopwords()
        query_prep = preprocess_text(state["query"], stopwords=sw)

        if query_prep["stemmed_tokens"]:
            retriever = BM25Retriever(docs, k1=state["k1"], b=state["b"])
            bm25_output = retriever.search(query_prep["stemmed_tokens"])
            all_res = bm25_output["results"]
            matched_docs_cnt = sum(1 for r in all_res if r["score"] > 0)
            shown_results = (
                [r for r in all_res if r["score"] > 0]
                if state["only_nonzero"]
                else all_res
            )

            top_nz = [r for r in all_res[:15] if r["score"] > 0]
            if top_nz:
                max_score = top_nz[0]["score"] or 1.0
                bm25_top15 = [
                    {
                        "label": f"#{r['rank']} {r['filename'][:30]}",
                        "score": r["score"],
                        "width": round((r["score"] / max_score) * 100, 1),
                    }
                    for r in top_nz
                ]

            if all_res:
                if state["bm25_doc"]:
                    picked_bm25 = next(
                        (r for r in all_res if r["rel_path"] == state["bm25_doc"]),
                        all_res[0],
                    )
                else:
                    picked_bm25 = all_res[0]
                state["bm25_doc"] = picked_bm25["rel_path"]

    return render_template(
        "index.html",
        state=state,
        all_exts=ALL_EXTS_SORTED,
        subfolders=subfolders,
        notice=notice,
        all_files=all_files,
        docs=docs,
        failed_docs=failed_docs,
        ext_counts=ext_counts,
        total_stems_corpus=total_stems_corpus,
        avgdl_val=avgdl_val,
        stopwords_count=stopwords_count,
        sel_read=sel_read,
        sel_prep=sel_prep,
        removed_top40=removed_top40,
        sel_stem=sel_stem,
        stem_freq_rows=stem_freq_rows,
        stem_top15=stem_top15,
        stem_map_rows=stem_map_rows,
        changed_count=changed_count,
        corpus_summary_rows=corpus_summary_rows,
        query_prep=query_prep,
        bm25_output=bm25_output,
        shown_results=shown_results,
        matched_docs_cnt=matched_docs_cnt,
        bm25_top15=bm25_top15,
        picked_bm25=picked_bm25,
        dl_kata_dasar_url=_build_query_url("download_kata_dasar", state),
        dl_ringkasan_url=_build_query_url("download_ringkasan_korpus", state),
        dl_bm25_url=_build_query_url("download_bm25", state),
    )


@app.route("/refresh", methods=["POST"])
def refresh_cache():
    """Menghapus cache JSON & memori agar korpus dibaca ulang dari disk."""
    with _CORPUS_LOCK:
        _CORPUS_CACHE.clear()
        if CACHE_FILE.exists():
            try:
                CACHE_FILE.unlink()
            except OSError:
                pass
    state = _parse_state(request.form)
    return redirect(_build_query_url("index", state))


@app.route("/download/kata-dasar", methods=["GET"])
def download_kata_dasar():
    state = _parse_state(request.args)
    root_dir = Path(state["folder_path"])
    if not root_dir.exists() or not state["exts"]:
        return Response("Korpus tidak tersedia.", status=400)

    corpus = _get_corpus(root_dir, state["folder"], state["exts"])
    sdoc = _find_doc(corpus["docs"], state["stem_doc"])
    if not sdoc:
        return Response("Dokumen tidak ditemukan.", status=404)

    sprep = sdoc["prep"]
    total_s = sprep["total_stemmed"] or 1
    rows = [
        [w, c, round((c / total_s) * 100, 2)]
        for w, c in sprep["stem_counter"].most_common()
    ]
    return _csv_response(
        ["Kata Dasar", "Jumlah", "Persentase (%)"],
        rows,
        f"kata_dasar_{sdoc['path'].stem}.csv",
    )


@app.route("/download/ringkasan-korpus", methods=["GET"])
def download_ringkasan_korpus():
    state = _parse_state(request.args)
    root_dir = Path(state["folder_path"])
    if not root_dir.exists() or not state["exts"]:
        return Response("Korpus tidak tersedia.", status=400)

    corpus = _get_corpus(root_dir, state["folder"], state["exts"])
    rows = []
    for idx_d, d in enumerate(corpus["docs"], start=1):
        top5 = ", ".join(
            f"{w} ({c})" for w, c in d["prep"]["stem_counter"].most_common(5)
        )
        rows.append(
            [
                idx_d,
                d["filename"],
                d["folder"],
                d["ext"],
                d["prep"]["total_stemmed"],
                d["prep"]["unique_stems"],
                top5,
            ]
        )
    return _csv_response(
        [
            "No",
            "Nama File",
            "Folder",
            "Ekstensi",
            "Total Kata Dasar",
            "Kata Dasar Unik",
            "5 Kata Dasar Teratas",
        ],
        rows,
        "ringkasan_kata_dasar_korpus.csv",
    )


@app.route("/download/bm25", methods=["GET"])
def download_bm25():
    state = _parse_state(request.args)
    root_dir = Path(state["folder_path"])
    if not root_dir.exists() or not state["exts"]:
        return Response("Korpus tidak tersedia.", status=400)

    corpus = _get_corpus(root_dir, state["folder"], state["exts"])
    if not corpus["docs"]:
        return Response("Belum ada dokumen terbaca.", status=400)

    query_prep = preprocess_text(state["query"], stopwords=corpus["stopwords"])
    if not query_prep["stemmed_tokens"]:
        return Response("Query kosong setelah filtering stopword.", status=400)

    retriever = BM25Retriever(corpus["docs"], k1=state["k1"], b=state["b"])
    output = retriever.search(query_prep["stemmed_tokens"])
    results = output["results"]
    if state["only_nonzero"]:
        results = [r for r in results if r["score"] > 0]

    rows = [
        [
            r["rank"],
            round(r["score"], 4),
            r["matched_terms"],
            r["filename"],
            r["folder"],
            r["ext"],
            r["doc_len"],
        ]
        for r in results
    ]
    return _csv_response(
        [
            "Peringkat",
            "Skor BM25",
            "Term Cocok",
            "Nama File",
            "Folder / Anggota",
            "Ekstensi",
            "Panjang |D|",
        ],
        rows,
        "hasil_peringkat_bm25.csv",
    )


if __name__ == "__main__":
    # use_reloader=False mencegah proses ganda yang bentrok dengan Word COM (.doc) di Windows
    app.run(host="127.0.0.1", port=5000, debug=True, use_reloader=False)