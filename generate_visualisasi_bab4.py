"""
Skrip mandiri pembuat grafik laporan BAB IV — Sistem Temu Balik Dokumen (IFB-307)
Kelompok 2 — Institut Teknologi Nasional (ITENAS) Bandung

Membaca data hasil ekstraksi dari `.cache/extracted_cache.json`, memproses ulang
dengan `src.preprocessing` dan `src.retrieval`, lalu menghasilkan:
1. output_visualisasi/Gambar_4_1_Karakteristik_Korpus.png
2. output_visualisasi/Gambar_4_2_Sensitivitas_BM25.png

Penggunaan:
    python generate_visualisasi_bab4.py
"""

from collections import Counter
import json
from pathlib import Path
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
import numpy as np

from src.preprocessing import load_stopwords, preprocess_text
from src.retrieval import BM25Retriever

# ================= KONFIGURASI =================
BASE_DIR = Path(__file__).resolve().parent
CACHE_FILE = BASE_DIR / ".cache" / "extracted_cache.json"
OUTPUT_DIR = BASE_DIR / "output_visualisasi"

FIG_4_1_PATH = OUTPUT_DIR / "Gambar_4_1_Karakteristik_Korpus.png"
FIG_4_2_PATH = OUTPUT_DIR / "Gambar_4_2_Sensitivitas_BM25.png"

QUERY_TEXT = "sistem informasi"
K1_GRID = [0.5, 1.0, 1.5, 2.0, 2.5, 3.0]
B_GRID = [0.00, 0.25, 0.50, 0.75, 1.00]
DEFAULT_K1 = 1.5
DEFAULT_B = 0.75

# Urutan subfolder yang ditampilkan pada Grafik 4.1 (a).
# Setiap entri menyediakan daftar kandidat nama folder agar tetap kompatibel
# apabila nama folder di cache memakai NRP versi lama maupun terbaru.
FOLDER_SPECS = [
    {
        "candidates": ("152024_fahkri", "152024039_fahkri"),
        "label": "Fahkri\n(Pertanian & Pangan)",
        "color": "#1D4ED8",
    },
    {
        "candidates": ("152024044_naufal",),
        "label": "Naufal\n(Sistem Informasi)",
        "color": "#0284C7",
    },
    {
        "candidates": ("152024077_azizan",),
        "label": "Azizan\n(Teknik Informatika)",
        "color": "#0D9488",
    },
    {
        "candidates": ("152024077_zulfadli", "152024119_zulfadli"),
        "label": "Zulfadli\n(Akuntansi)",
        "color": "#64748B",
    },
]

# Empat dokumen representatif untuk Grafik 4.2
TARGET_DOC_SPECS = [
    {
        "rel_path": "152024044_naufal/jurnal_074_LITERATURE REVIEW DETERMINASI SISTEM INFORMASI MANAJEME.docx",
        "short_name": "jurnal_074",
        "color": "#1D4ED8",
        "marker": "o",
    },
    {
        "rel_path": "152024044_naufal/jurnal_004_Fleksibilitas Sistem Informasi dari Perspektif Pengguna.txt",
        "short_name": "jurnal_004",
        "color": "#0284C7",
        "marker": "s",
    },
    {
        "rel_path": "152024044_naufal/jurnal_015_SISTEM INFORMASI MANAJEMEN.txt",
        "short_name": "jurnal_015",
        "color": "#0D9488",
        "marker": "^",
    },
    {
        "rel_path": "152024077_azizan/jurnal_070_Sistem_Informasi_Manajemen_Himpunan_Mahasiswa_Informati.pdf",
        "short_name": "jurnal_070",
        "color": "#DC2626",
        "marker": "D",
    },
]

ENGLISH_STOPWORDS = {
    "the", "of", "and", "in", "to", "a", "for", "is", "on", "with",
    "as", "by", "at", "an", "from", "that", "this", "are", "be", "or",
    "it", "not", "was", "were", "has", "have", "had", "but", "their",
    "which", "will", "can", "also", "been", "more", "than", "into",
}

# Palet warna umum
COLOR_BLUE = "#2563EB"
COLOR_RED = "#DC2626"
COLOR_ORANGE = "#F59E0B"
COLOR_GRID = "#94A3B8"
COLOR_TEXT = "#0F172A"
COLOR_TEXT_SOFT = "#1E293B"
# ===============================================


def fmt_int_id(value: int | float) -> str:
    """Format bilangan bulat gaya Indonesia (pemisah ribuan titik)."""
    return f"{int(round(value)):,}".replace(",", ".")


def fmt_dec_id(value: float, digits: int = 1) -> str:
    """Format desimal gaya Indonesia (titik ribuan, koma desimal)."""
    raw = f"{value:,.{digits}f}"
    return raw.replace(",", "_").replace(".", ",").replace("_", ".")


def configure_matplotlib() -> None:
    """Menetapkan gaya visual akademik & bersih."""
    plt.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "font.size": 9.5,
            "axes.titlesize": 10.6,
            "axes.titleweight": "bold",
            "axes.titlecolor": COLOR_TEXT,
            "axes.labelsize": 9.5,
            "axes.labelweight": "bold",
            "axes.labelcolor": COLOR_TEXT_SOFT,
            "axes.edgecolor": COLOR_TEXT_SOFT,
            "axes.linewidth": 0.9,
            "xtick.color": COLOR_TEXT_SOFT,
            "ytick.color": COLOR_TEXT_SOFT,
            "figure.facecolor": "#FFFFFF",
            "axes.facecolor": "#FFFFFF",
            "savefig.facecolor": "#FFFFFF",
        }
    )


def style_axes(ax, grid_axis: str = "both") -> None:
    """Menghilangkan spine atas/kanan dan memasang grid putus-putus tipis."""
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.grid(
        axis=grid_axis,
        linestyle=":",
        linewidth=0.75,
        alpha=0.55,
        color=COLOR_GRID,
    )
    ax.set_axisbelow(True)


def parse_rel_path(raw_path: str) -> tuple[str, str, str, str]:
    """
    Menormalisasi path menjadi (rel_path, folder, filename, ext)
    dengan memotong bagian setelah '/dokumen/'.
    """
    normalized = raw_path.replace("\\", "/")
    marker = "/dokumen/"
    lower_norm = normalized.lower()
    if marker in lower_norm:
        idx = lower_norm.rfind(marker)
        rel_path = normalized[idx + len(marker) :].lstrip("/")
    else:
        rel_path = normalized.lstrip("/")

    parts = [p for p in rel_path.split("/") if p]
    if len(parts) >= 2:
        folder = parts[0]
        filename = parts[-1]
    else:
        folder = "(root)"
        filename = parts[-1] if parts else normalized

    ext = Path(filename).suffix.lower()
    return rel_path, folder, filename, ext


def load_corpus_from_cache(cache_path: Path) -> tuple[list[dict], set[str]]:
    """Memuat dokumen dari `.cache/extracted_cache.json` dan menjalankan preprocessing."""
    if not cache_path.exists():
        raise FileNotFoundError(
            f"File cache tidak ditemukan: {cache_path}. "
            "Jalankan aplikasi web terlebih dahulu agar cache ekstraksi terbentuk."
        )

    raw_cache: dict = json.loads(cache_path.read_text(encoding="utf-8"))
    stopwords = load_stopwords()

    docs: list[dict] = []
    # Urutkan kunci path secara case-insensitive agar konsisten dengan list_documents
    for path_key in sorted(raw_cache.keys(), key=lambda p: p.lower()):
        entry = raw_cache[path_key]
        text = entry.get("text", "") if isinstance(entry, dict) else ""
        if not text:
            continue

        rel_path, folder, filename, ext = parse_rel_path(path_key)
        prep = preprocess_text(text, stopwords=stopwords)
        docs.append(
            {
                "filename": filename,
                "rel_path": rel_path,
                "folder": folder,
                "ext": ext,
                "prep": prep,
            }
        )

    if not docs:
        raise RuntimeError(f"Tidak ada dokumen berisi teks di dalam {cache_path}.")

    return docs, stopwords


def resolve_folder_key(grouped: dict[str, list[int]], candidates: tuple[str, ...]) -> str:
    """Mencocokkan nama folder sesuai urutan kandidat."""
    for name in candidates:
        if name in grouped:
            return name
    available = ", ".join(sorted(grouped.keys()))
    raise KeyError(
        f"Subfolder tidak ditemukan untuk kandidat {candidates}. "
        f"Subfolder yang tersedia di cache: {available}"
    )


def create_gambar_4_1(docs: list[dict], out_path: Path) -> tuple[float, list[tuple[str, int]], list[str]]:
    """Membuat Gambar 4.1: Distribusi Panjang Dokumen & 15 Term (Stem) Teratas."""
    grouped: dict[str, list[int]] = {}
    for d in docs:
        grouped.setdefault(d["folder"], []).append(d["prep"]["total_stemmed"])

    all_lengths = [d["prep"]["total_stemmed"] for d in docs]
    avgdl = float(np.mean(all_lengths))

    ordered_keys: list[str] = []
    data_lists: list[list[int]] = []
    labels: list[str] = []
    box_colors: list[str] = []
    means: list[float] = []

    for spec in FOLDER_SPECS:
        key = resolve_folder_key(grouped, spec["candidates"])
        vals = grouped[key]
        ordered_keys.append(key)
        data_lists.append(vals)
        labels.append(spec["label"])
        box_colors.append(spec["color"])
        means.append(float(np.mean(vals)))

    n_per_folder = len(data_lists[0]) if data_lists else 0
    same_count = all(len(v) == n_per_folder for v in data_lists)
    count_note = f"n = {n_per_folder}/folder" if same_count else f"N = {len(docs)}"

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13, 5.2))

    # --- Subplot (a): Boxplot Panjang Dokumen per Subfolder ---
    bp = ax1.boxplot(
        data_lists,
        patch_artist=True,
        widths=0.52,
        medianprops={"color": COLOR_TEXT, "linewidth": 1.6},
        whiskerprops={"color": COLOR_TEXT_SOFT, "linewidth": 1.0},
        capprops={"color": COLOR_TEXT_SOFT, "linewidth": 1.0},
        flierprops={
            "marker": "o",
            "markersize": 2.9,
            "markerfacecolor": "#94A3B8",
            "markeredgecolor": "none",
            "alpha": 0.6,
        },
    )
    for idx, patch in enumerate(bp["boxes"]):
        patch.set_facecolor(box_colors[idx])
        patch.set_alpha(0.78)
        patch.set_edgecolor(COLOR_TEXT)
        patch.set_linewidth(0.95)

    ax1.axhline(avgdl, color=COLOR_RED, linestyle="--", linewidth=1.35, zorder=2)
    ax1.scatter(
        range(1, len(means) + 1),
        means,
        color=COLOR_ORANGE,
        edgecolor=COLOR_TEXT,
        linewidth=0.85,
        s=48,
        zorder=5,
    )

    ax1.set_yscale("log")
    ax1.set_ylim(25, 45000)
    ax1.set_xticks(range(1, len(labels) + 1))
    ax1.set_xticklabels(labels, fontsize=8.3, color=COLOR_TEXT_SOFT)
    ax1.set_ylabel("Panjang Dokumen |D| (stem, skala log)")
    ax1.set_title(
        f"(a) Distribusi Panjang Dokumen per Subfolder ({count_note})",
        pad=10,
    )
    style_axes(ax1, grid_axis="y")

    legend_a = [
        Line2D(
            [0],
            [0],
            color=COLOR_RED,
            linestyle="--",
            linewidth=1.35,
            label=f"avgdl korpus ({fmt_dec_id(avgdl, 1)} stem)",
        ),
        Line2D(
            [0],
            [0],
            marker="o",
            color="none",
            markerfacecolor=COLOR_ORANGE,
            markeredgecolor=COLOR_TEXT,
            markeredgewidth=0.85,
            markersize=7.2,
            label="Rata-rata subfolder",
        ),
    ]
    ax1.legend(
        handles=legend_a,
        loc="lower left",
        fontsize=8.2,
        frameon=True,
        facecolor="#FFFFFF",
        edgecolor="#CBD5E1",
    )

    # --- Subplot (b): 15 Term (Stem) Teratas Seluruh Korpus ---
    global_tf: Counter = Counter()
    for d in docs:
        global_tf.update(d["prep"]["stem_counter"])

    top15 = global_tf.most_common(15)
    terms_plot = [t for t, _ in top15][::-1]
    counts_plot = [c for _, c in top15][::-1]
    bar_colors = [COLOR_RED if t in ENGLISH_STOPWORDS else COLOR_BLUE for t in terms_plot]

    bars = ax2.barh(terms_plot, counts_plot, color=bar_colors, height=0.68, edgecolor="none")
    max_count = max(counts_plot) if counts_plot else 1
    ax2.set_xlim(0, max_count * 1.18)

    for bar, val in zip(bars, counts_plot):
        ax2.text(
            bar.get_width() + max_count * 0.015,
            bar.get_y() + bar.get_height() / 2,
            fmt_int_id(val),
            va="center",
            ha="left",
            fontsize=8.1,
            color=COLOR_TEXT,
            fontweight="medium",
        )

    ax2.set_xlabel("Total Frekuensi Kemunculan (TF Global)")
    ax2.set_title(
        f"(b) 15 Term (Stem) Teratas pada Seluruh Korpus (N = {len(docs)})",
        pad=10,
    )
    style_axes(ax2, grid_axis="x")

    legend_b = [
        Patch(facecolor=COLOR_BLUE, label="Term topik/umum Indonesia"),
        Patch(facecolor=COLOR_RED, label="Stopword bahasa Inggris"),
    ]
    ax2.legend(
        handles=legend_b,
        loc="lower right",
        fontsize=8.2,
        frameon=True,
        facecolor="#FFFFFF",
        edgecolor="#CBD5E1",
    )

    fig.tight_layout(w_pad=2.5)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=200, bbox_inches="tight")
    plt.close(fig)

    return avgdl, top15, ordered_keys


def resolve_target_docs(docs: list[dict]) -> list[tuple[int, dict]]:
    """Mencari & memvalidasi 4 dokumen representatif untuk Grafik 4.2."""
    by_rel_path = {d["rel_path"]: idx for idx, d in enumerate(docs)}
    by_rel_lower = {d["rel_path"].lower(): idx for idx, d in enumerate(docs)}

    resolved: list[tuple[int, dict]] = []
    missing: list[str] = []

    for spec in TARGET_DOC_SPECS:
        target = spec["rel_path"]
        idx = by_rel_path.get(target)
        if idx is None:
            idx = by_rel_lower.get(target.lower())
        if idx is None:
            missing.append(target)
        else:
            resolved.append((idx, spec))

    if missing:
        detail = "\n  - ".join(missing)
        raise FileNotFoundError(
            "Dokumen representatif berikut tidak ditemukan di `.cache/extracted_cache.json`:\n"
            f"  - {detail}\n"
            "Periksa kembali nama file dan subfolder di dalam cache."
        )

    return resolved


def compute_non_overlapping_offsets(
    values: list[int],
    min_gap: float = 8.0,
    min_y: float = -8.0,
    max_y: float = 146.0,
) -> list[float]:
    """
    Menghitung posisi vertikal anotasi `#N` agar label yang berdekatan
    (mis. #1, #2, dan #5 di sisi kanan) tidak saling bertumpuk.
    """
    order = sorted(range(len(values)), key=lambda i: values[i])
    adjusted = [float(v) for v in values]

    # Dorong ke bawah bila terlalu dekat
    for k in range(1, len(order)):
        prev_i = order[k - 1]
        cur_i = order[k]
        if adjusted[cur_i] - adjusted[prev_i] < min_gap:
            adjusted[cur_i] = adjusted[prev_i] + min_gap

    # Pastikan tidak melewati batas atas/bawah
    if adjusted[order[-1]] > max_y:
        shift = adjusted[order[-1]] - max_y
        for i in order:
            adjusted[i] -= shift
    if adjusted[order[0]] < min_y:
        shift = min_y - adjusted[order[0]]
        for i in order:
            adjusted[i] += shift

    return adjusted


def create_gambar_4_2(
    docs: list[dict],
    stopwords: set[str],
    out_path: Path,
) -> list[dict]:
    """Membuat Gambar 4.2: Sensitivitas Skor (k1) & Pergeseran Peringkat (b)."""
    q_prep = preprocess_text(QUERY_TEXT, stopwords=stopwords)
    q_tokens = q_prep["stemmed_tokens"]
    if not q_tokens:
        raise ValueError(f"Query '{QUERY_TEXT}' kosong setelah filtering stopword.")

    targets = resolve_target_docs(docs)
    target_indices = [idx for idx, _ in targets]

    # Sweep k1 (b tetap 0.75)
    scores_by_k1: dict[int, list[float]] = {idx: [] for idx in target_indices}
    for k1 in K1_GRID:
        results = BM25Retriever(docs, k1=k1, b=DEFAULT_B).search(q_tokens)["results"]
        score_map = {r["doc_index"]: r["score"] for r in results}
        for idx in target_indices:
            scores_by_k1[idx].append(score_map[idx])

    # Sweep b (k1 tetap 1.5)
    ranks_by_b: dict[int, list[int]] = {idx: [] for idx in target_indices}
    for b in B_GRID:
        results = BM25Retriever(docs, k1=DEFAULT_K1, b=b).search(q_tokens)["results"]
        rank_map = {r["doc_index"]: r["rank"] for r in results}
        for idx in target_indices:
            ranks_by_b[idx].append(rank_map[idx])

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.2, 5.2))

    # --- Subplot (a): Sensitivitas Skor terhadap k1 ---
    for idx, spec in targets:
        dl = docs[idx]["prep"]["total_stemmed"]
        label = f"{spec['short_name']} (|D|={fmt_int_id(dl)})"
        ax1.plot(
            K1_GRID,
            scores_by_k1[idx],
            color=spec["color"],
            marker=spec["marker"],
            markersize=6.0,
            linewidth=2.0,
            label=label,
        )

    ax1.axvline(DEFAULT_K1, color=COLOR_GRID, linestyle="--", linewidth=1.2, zorder=1)
    y_min_a, y_max_a = ax1.get_ylim()
    ax1.set_ylim(y_min_a - (y_max_a - y_min_a) * 0.04, y_max_a)
    y_low, y_high = ax1.get_ylim()
    ax1.text(
        DEFAULT_K1 + 0.045,
        y_low + (y_high - y_low) * 0.03,
        f"default\nk1 = {fmt_dec_id(DEFAULT_K1, 1)}",
        fontsize=8.0,
        color="#475569",
        va="bottom",
        ha="left",
    )

    ax1.set_xticks(K1_GRID)
    ax1.set_xlabel(f"Parameter Saturasi Frekuensi (k1), b = {fmt_dec_id(DEFAULT_B, 2)} tetap")
    ax1.set_ylabel("Skor Okapi BM25")
    ax1.set_title(f"(a) Sensitivitas Skor terhadap k1 ('{QUERY_TEXT}')", pad=10)
    ax1.legend(
        loc="upper left",
        fontsize=8.1,
        frameon=True,
        facecolor="#FFFFFF",
        edgecolor="#CBD5E1",
    )
    style_axes(ax1, grid_axis="both")

    # --- Subplot (b): Pergeseran Peringkat terhadap b ---
    left_ranks = [ranks_by_b[idx][0] for idx, _ in targets]
    right_ranks = [ranks_by_b[idx][-1] for idx, _ in targets]

    # Offset vertikal manual agar label tidak saling bertumpuk (khususnya #1, #2, #5 di kanan)
    left_label_y = compute_non_overlapping_offsets(left_ranks, min_gap=9.5, min_y=-6.0, max_y=146.0)
    right_label_y = compute_non_overlapping_offsets(right_ranks, min_gap=9.5, min_y=-6.0, max_y=146.0)

    # Setelan eksplisit untuk jarak ekstra rapi bila peringkat kanan berdekatan (#1, #2, #5)
    for pos, (idx, spec) in enumerate(targets):
        dl = docs[idx]["prep"]["total_stemmed"]
        label = f"{spec['short_name']} (|D|={fmt_int_id(dl)})"
        ax2.plot(
            B_GRID,
            ranks_by_b[idx],
            color=spec["color"],
            marker=spec["marker"],
            markersize=6.0,
            linewidth=2.0,
            label=label,
        )

        ax2.text(
            B_GRID[0] - 0.03,
            left_label_y[pos],
            f"#{left_ranks[pos]}",
            color=spec["color"],
            fontsize=8.0,
            fontweight="bold",
            ha="right",
            va="center",
        )
        ax2.text(
            B_GRID[-1] + 0.03,
            right_label_y[pos],
            f"#{right_ranks[pos]}",
            color=spec["color"],
            fontsize=8.0,
            fontweight="bold",
            ha="left",
            va="center",
        )

    ax2.axvline(DEFAULT_B, color=COLOR_GRID, linestyle="--", linewidth=1.2, zorder=1)
    ax2.set_xlim(-0.14, 1.15)
    ax2.set_ylim(152, -14)
    ax2.set_xticks(B_GRID)
    ax2.set_xticklabels([f"{b:.2f}" for b in B_GRID])
    ax2.text(
        DEFAULT_B + 0.02,
        142,
        f"default\nb = {fmt_dec_id(DEFAULT_B, 2)}",
        fontsize=8.0,
        color="#475569",
        va="bottom",
        ha="left",
    )

    ax2.set_xlabel(f"Parameter Normalisasi Panjang (b), k1 = {fmt_dec_id(DEFAULT_K1, 1)} tetap")
    ax2.set_ylabel("Peringkat Dokumen (lebih kecil = lebih tinggi)")
    ax2.set_title(f"(b) Pergeseran Peringkat terhadap b ('{QUERY_TEXT}')", pad=10)
    ax2.legend(
        loc="center left",
        bbox_to_anchor=(0.02, 0.36),
        fontsize=8.0,
        frameon=True,
        facecolor="#FFFFFF",
        edgecolor="#CBD5E1",
    )
    style_axes(ax2, grid_axis="both")

    fig.tight_layout(w_pad=2.5)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=200, bbox_inches="tight")
    plt.close(fig)

    summary = []
    for idx, spec in targets:
        summary.append(
            {
                "short_name": spec["short_name"],
                "rel_path": docs[idx]["rel_path"],
                "doc_len": docs[idx]["prep"]["total_stemmed"],
                "rank_b0": ranks_by_b[idx][0],
                "rank_b075": ranks_by_b[idx][B_GRID.index(DEFAULT_B)],
                "rank_b1": ranks_by_b[idx][-1],
                "score_k1_def": scores_by_k1[idx][K1_GRID.index(DEFAULT_K1)],
            }
        )
    return summary


def main() -> int:
    configure_matplotlib()
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    docs, stopwords = load_corpus_from_cache(CACHE_FILE)
    avgdl, top15, ordered_folders = create_gambar_4_1(docs, FIG_4_1_PATH)
    bm25_summary = create_gambar_4_2(docs, stopwords, FIG_4_2_PATH)

    print("=== RINGKASAN VISUALISASI BAB IV ===")
    print(f"Total dokumen (N) : {fmt_int_id(len(docs))}")
    print(f"avgdl korpus      : {fmt_dec_id(avgdl, 1)} stem")
    print(f"Urutan subfolder  : {', '.join(ordered_folders)}")
    print("\n15 Stem Teratas (TF Global):")
    for rank, (term, freq) in enumerate(top15, start=1):
        tag = " [stopword EN]" if term in ENGLISH_STOPWORDS else ""
        print(f"  {rank:2d}. {term:<12} {fmt_int_id(freq):>6}{tag}")

    print(f"\nPergeseran Peringkat BM25 (query: '{QUERY_TEXT}'):")
    for row in bm25_summary:
        print(
            f"  - {row['short_name']} (|D|={fmt_int_id(row['doc_len'])}): "
            f"b=0.00 -> #{row['rank_b0']}, "
            f"b=0.75 -> #{row['rank_b075']}, "
            f"b=1.00 -> #{row['rank_b1']} "
            f"(skor default={fmt_dec_id(row['score_k1_def'], 4)})"
        )

    print("\nFile PNG berhasil dibuat:")
    for img_path in (FIG_4_1_PATH, FIG_4_2_PATH):
        size_kb = img_path.stat().st_size / 1024
        print(f"  - {img_path} ({fmt_dec_id(size_kb, 1)} KB)")

    return 0


if __name__ == "__main__":
    sys.exit(main())
