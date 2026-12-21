"""
Skrip Visualisasi Laporan Tugas Besar — Sistem Temu Balik Dokumen (IFB-307)
Kelompok 2 — Institut Teknologi Nasional (ITENAS) Bandung

Menghasilkan 2 gambar grafik siap pakai untuk laporan/makalah:
1. output/distribusi_korpus.png
   (a) Distribusi panjang dokumen |D| per subfolder (skala log)
   (b) 15 term (stem) teratas pada seluruh korpus
2. output/sensitivitas_bm25.png
   (a) Sensitivitas skor Okapi BM25 terhadap parameter k1 (b = 0.75 tetap)
   (b) Pergeseran peringkat dokumen terhadap parameter b (k1 = 1.5 tetap)

Cara menjalankan:
    python visualisasi.py
    python visualisasi.py --query "sistem informasi"
"""

import argparse
from collections import Counter
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
import numpy as np

from src.document_reader import ALLOWED_EXTENSIONS, list_documents, read_documents_batch
from src.preprocessing import load_stopwords, preprocess_text
from src.retrieval import BM25Retriever

# ================= KONFIGURASI =================
BASE_DIR = Path(__file__).resolve().parent
CORPUS_DIR = BASE_DIR / "dokumen"
CACHE_FILE = BASE_DIR / ".cache" / "extracted_cache.json"
OUTPUT_DIR = BASE_DIR / "output"

DEFAULT_QUERY = "sistem informasi"
K1_VALUES = [0.5, 1.0, 1.5, 2.0, 2.5, 3.0]
B_VALUES = [0.00, 0.25, 0.50, 0.75, 1.00]
DEFAULT_K1 = 1.5
DEFAULT_B = 0.75

# Opsional: isi dengan nama/potongan rel_path untuk memilih 4 dokumen manual,
# misalnya: ["152024044_naufal/jurnal_074", "152024044_naufal/jurnal_004", ...]
# Kosongkan [] agar sistem memilih otomatis 4 dokumen dengan panjang bervariasi.
TARGET_DOCS: list[str] = []

# Label rapi untuk setiap subfolder korpus
FOLDER_LABELS = {
    "152024039_fahkri": "Fakhri\n(Pertanian & Pangan)",
    "152024044_naufal": "Naufal\n(Sistem Informasi)",
    "152024077_azizan": "Azizan\n(Teknik Informatika)",
    "152024119_zulfadli": "Zulfadli\n(Akuntansi)",
}

# Stopword Bahasa Inggris umum yang sering muncul pada abstrak jurnal dwibahasa
ENGLISH_STOPWORDS = {
    "the", "of", "and", "in", "to", "a", "for", "is", "on", "with",
    "as", "by", "at", "an", "from", "that", "this", "are", "be", "or",
    "it", "not", "was", "were", "has", "have", "had", "but", "their",
    "which", "will", "can", "also", "been", "more", "than", "into",
}

BOX_COLORS = ["#5c7de0", "#4da3e0", "#41a6a4", "#95a3b8"]
LINE_STYLES = [
    ("#2b5bb8", "o"),
    ("#2c8ec2", "s"),
    ("#1b9e8e", "^"),
    ("#c83737", "D"),
]
# ===============================================


def fmt_int(num: int | float) -> str:
    """Format angka bulat dengan pemisah ribuan titik (gaya Indonesia)."""
    return f"{int(round(num)):,}".replace(",", ".")


def fmt_dec(num: float, digits: int = 1) -> str:
    """Format angka desimal gaya Indonesia (titik ribuan, koma desimal)."""
    s = f"{num:,.{digits}f}"
    return s.replace(",", "_").replace(".", ",").replace("_", ".")


def short_doc_label(doc: dict) -> str:
    """Ringkas nama file menjadi bentuk pendek, mis. jurnal_074 (|D|=2.220)."""
    parts = doc["path"].stem.split("_")
    short_name = "_".join(parts[:2]) if len(parts) >= 2 else doc["path"].stem[:14]
    dl = doc["prep"]["total_stemmed"]
    return f"{short_name} (|D|={fmt_int(dl)})"


def load_corpus() -> list[dict]:
    """Memuat seluruh korpus dari cache / disk dan menjalankan preprocessing."""
    print(f"Memuat dokumen dari: {CORPUS_DIR}")
    entries = list_documents(CORPUS_DIR, selected_folder="Semua Folder", allowed_exts=ALLOWED_EXTENSIONS)
    raw_docs = read_documents_batch(entries, cache_path=CACHE_FILE, use_cache=True)
    stopwords = load_stopwords()

    docs = []
    for item in raw_docs:
        if item["text"]:
            prep = preprocess_text(item["text"], stopwords=stopwords)
            docs.append({**item, "prep": prep})

    print(f"Berhasil memproses {len(docs)} dokumen dari {len(entries)} file.")
    return docs


def setup_style() -> None:
    plt.rcParams.update({
        "font.family": "DejaVu Sans",
        "font.size": 9.5,
        "axes.titlesize": 10.5,
        "axes.titleweight": "bold",
        "axes.labelsize": 9.5,
        "axes.labelweight": "bold",
        "axes.edgecolor": "#444444",
        "axes.linewidth": 0.9,
        "figure.facecolor": "white",
        "axes.facecolor": "white",
    })


def clean_axes(ax, axis: str = "both") -> None:
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.grid(axis=axis, linestyle=":", linewidth=0.7, alpha=0.45, color="#b0b0b0")
    ax.set_axisbelow(True)


def plot_corpus_overview(docs: list[dict], out_path: Path) -> None:
    """Gambar 1: Distribusi panjang dokumen per subfolder + 15 term teratas."""
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.6, 5.6))

    # --- Panel (a): Boxplot panjang dokumen per subfolder ---
    grouped: dict[str, list[int]] = {}
    for d in docs:
        grouped.setdefault(d["folder"], []).append(d["prep"]["total_stemmed"])

    # Urutkan subfolder dari median terpanjang ke terpendek
    ordered = sorted(
        grouped.items(),
        key=lambda kv: float(np.median(kv[1])),
        reverse=True,
    )
    labels = [FOLDER_LABELS.get(k, k) for k, _ in ordered]
    data_lists = [v for _, v in ordered]
    means = [float(np.mean(v)) for v in data_lists]
    all_lengths = [d["prep"]["total_stemmed"] for d in docs]
    avgdl = float(np.mean(all_lengths)) if all_lengths else 0.0
    n_per_folder = len(data_lists[0]) if data_lists else 0

    bp = ax1.boxplot(
        data_lists,
        patch_artist=True,
        widths=0.52,
        medianprops={"color": "#111111", "linewidth": 1.6},
        whiskerprops={"color": "#555555", "linewidth": 1.0},
        capprops={"color": "#555555", "linewidth": 1.0},
        flierprops={"marker": "o", "markersize": 2.8, "markerfacecolor": "#999999",
                    "markeredgecolor": "none", "alpha": 0.55},
    )
    for idx, patch in enumerate(bp["boxes"]):
        patch.set_facecolor(BOX_COLORS[idx % len(BOX_COLORS)])
        patch.set_edgecolor("#2c3e50")
        patch.set_linewidth(0.9)

    ax1.axhline(avgdl, color="#c0392b", linestyle="--", linewidth=1.25, zorder=2)
    ax1.scatter(
        range(1, len(means) + 1),
        means,
        color="#f1c40f",
        edgecolor="#222222",
        linewidth=0.7,
        s=42,
        zorder=5,
    )

    ax1.set_yscale("log")
    ax1.set_xticks(range(1, len(labels) + 1))
    ax1.set_xticklabels(labels, fontsize=8.3)
    ax1.set_ylabel("Panjang Dokumen |D| (stem, skala log)")
    ax1.set_title(f"(a) Distribusi Panjang Dokumen per Subfolder (n = {n_per_folder}/folder)", pad=10)
    clean_axes(ax1, axis="y")

    legend_handles_a = [
        Line2D([0], [0], color="#c0392b", linestyle="--", linewidth=1.3,
               label=f"avgdl korpus ({fmt_dec(avgdl)} stem)"),
        Line2D([0], [0], marker="o", color="w", markerfacecolor="#f1c40f",
               markeredgecolor="#222222", markersize=7, label="Rata-rata subfolder"),
    ]
    ax1.legend(handles=legend_handles_a, loc="lower left", fontsize=8.2,
               frameon=True, facecolor="white", edgecolor="#dddddd")

    # --- Panel (b): 15 term (stem) teratas seluruh korpus ---
    global_tf: Counter = Counter()
    for d in docs:
        global_tf.update(d["prep"]["stem_counter"])

    top15 = global_tf.most_common(15)
    terms = [t for t, _ in top15][::-1]
    counts = [c for _, c in top15][::-1]
    bar_colors = [
        "#de4545" if t in ENGLISH_STOPWORDS else "#4c84e6"
        for t in terms
    ]

    bars = ax2.barh(terms, counts, color=bar_colors, height=0.68, edgecolor="none")
    max_count = max(counts) if counts else 1
    ax2.set_xlim(0, max_count * 1.18)

    for bar, val in zip(bars, counts):
        ax2.text(
            bar.get_width() + max_count * 0.015,
            bar.get_y() + bar.get_height() / 2,
            fmt_int(val),
            va="center",
            ha="left",
            fontsize=8.1,
            color="#222222",
        )

    ax2.set_xlabel("Total Frekuensi Kemunculan (TF Global)")
    ax2.set_title(f"(b) 15 Term (Stem) Teratas pada Seluruh Korpus (N = {len(docs)})", pad=10)
    clean_axes(ax2, axis="x")

    legend_handles_b = [
        Patch(facecolor="#4c84e6", label="Term topik/umum Indonesia"),
        Patch(facecolor="#de4545", label="Stopword bahasa Inggris"),
    ]
    ax2.legend(handles=legend_handles_b, loc="lower right", fontsize=8.2,
               frameon=True, facecolor="white", edgecolor="#dddddd")

    fig.tight_layout(w_pad=2.4)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=220, bbox_inches="tight")
    plt.close(fig)
    print(f"Tersimpan: {out_path}")


def pick_representative_docs(docs: list[dict], query_tokens: list[str]) -> list[int]:
    """
    Memilih 4 dokumen representatif (panjang -> sedang-panjang -> sedang -> pendek)
    yang cocok dengan semua term query agar kurva sensitivitas k1 & b jelas terlihat.
    """
    if TARGET_DOCS:
        picked = []
        for pattern in TARGET_DOCS:
            idx = next(
                (i for i, d in enumerate(docs) if pattern.lower() in d["rel_path"].lower()),
                None,
            )
            if idx is not None and idx not in picked:
                picked.append(idx)
        if picked:
            return picked[:4]

    unique_q = list(dict.fromkeys(query_tokens))
    all_matched = [
        i for i, d in enumerate(docs)
        if all(d["prep"]["stem_counter"].get(t, 0) > 0 for t in unique_q)
    ]
    if len(all_matched) < 4:
        all_matched = [
            i for i, d in enumerate(docs)
            if any(d["prep"]["stem_counter"].get(t, 0) > 0 for t in unique_q)
        ]

    # Urutkan dari dokumen terpanjang ke terpendek
    all_matched.sort(key=lambda i: docs[i]["prep"]["total_stemmed"], reverse=True)
    if len(all_matched) <= 4:
        return all_matched

    # Ambil 4 dokumen yang skornya kompetitif & panjangnya bervariasi (panjang -> pendek)
    base_res = BM25Retriever(docs, k1=DEFAULT_K1, b=DEFAULT_B).search(query_tokens)["results"]
    score_map = {r["doc_index"]: r["score"] for r in base_res}
    high_enough = [i for i in all_matched if score_map[i] >= np.median([score_map[j] for j in all_matched])]
    pool = high_enough if len(high_enough) >= 4 else all_matched

    # Cari 4 kuantil panjang dokumen agar terlihat jelas efek b terhadap peringkat
    indices = [
        0,
        len(pool) // 3,
        (2 * len(pool)) // 3,
        len(pool) - 1,
    ]
    selected = []
    for pos in indices:
        cand = pool[pos]
        if cand not in selected:
            selected.append(cand)
    return selected


def plot_bm25_sensitivity(docs: list[dict], query: str, out_path: Path) -> None:
    """Gambar 2: Sensitivitas skor terhadap k1 dan pergeseran peringkat terhadap b."""
    stopwords = load_stopwords()
    q_prep = preprocess_text(query, stopwords=stopwords)
    q_tokens = q_prep["stemmed_tokens"]
    if not q_tokens:
        raise ValueError(f"Query '{query}' kosong setelah stopword removal.")

    selected_indices = pick_representative_docs(docs, q_tokens)
    selected_docs = [docs[i] for i in selected_indices]

    print("Dokumen yang dianalisis:")
    for d in selected_docs:
        print(f"  - {d['rel_path']} (|D|={d['prep']['total_stemmed']})")

    # --- Hitung sweep k1 (b tetap) ---
    scores_by_k1: dict[int, list[float]] = {idx: [] for idx in selected_indices}
    for k1 in K1_VALUES:
        res = BM25Retriever(docs, k1=k1, b=DEFAULT_B).search(q_tokens)["results"]
        s_map = {r["doc_index"]: r["score"] for r in res}
        for idx in selected_indices:
            scores_by_k1[idx].append(s_map[idx])

    # --- Hitung sweep b (k1 tetap) ---
    ranks_by_b: dict[int, list[int]] = {idx: [] for idx in selected_indices}
    for b in B_VALUES:
        res = BM25Retriever(docs, k1=DEFAULT_K1, b=b).search(q_tokens)["results"]
        r_map = {r["doc_index"]: r["rank"] for r in res}
        for idx in selected_indices:
            ranks_by_b[idx].append(r_map[idx])

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.6, 5.6))

    # --- Panel (a): Skor terhadap k1 ---
    for pos, idx in enumerate(selected_indices):
        color, marker = LINE_STYLES[pos % len(LINE_STYLES)]
        ax1.plot(
            K1_VALUES,
            scores_by_k1[idx],
            color=color,
            marker=marker,
            markersize=5.8,
            linewidth=1.9,
            label=short_doc_label(docs[idx]),
        )

    ax1.axvline(DEFAULT_K1, color="#7f8c8d", linestyle="--", linewidth=1.1, zorder=1)
    y_min_a, y_max_a = ax1.get_ylim()
    ax1.text(
        DEFAULT_K1 + 0.04,
        y_min_a + (y_max_a - y_min_a) * 0.03,
        f"default\nk1 = {DEFAULT_K1}",
        fontsize=7.8,
        color="#555555",
        va="bottom",
    )
    ax1.set_xticks(K1_VALUES)
    ax1.set_xlabel(f"Parameter Saturasi Frekuensi (k1), b = {DEFAULT_B} tetap")
    ax1.set_ylabel("Skor Okapi BM25")
    ax1.set_title(f"(a) Sensitivitas Skor terhadap k1 ('{query}')", pad=10)
    ax1.legend(loc="upper left", fontsize=8.0, frameon=True, facecolor="white", edgecolor="#dddddd")
    clean_axes(ax1, axis="both")

    # --- Panel (b): Peringkat terhadap b ---
    all_ranks = [r for vals in ranks_by_b.values() for r in vals]
    max_rank = max(all_ranks) if all_ranks else 10
    spread = max(max_rank, 10)

    def spread_offsets(values: list[int], min_gap: float) -> list[float]:
        """Geser tipis posisi label Y agar teks peringkat tidak bertumpuk."""
        order = sorted(range(len(values)), key=lambda i: values[i])
        adjusted = [float(v) for v in values]
        for k in range(1, len(order)):
            prev_i, cur_i = order[k - 1], order[k]
            if adjusted[cur_i] - adjusted[prev_i] < min_gap:
                adjusted[cur_i] = adjusted[prev_i] + min_gap
        return adjusted

    left_ranks = [ranks_by_b[idx][0] for idx in selected_indices]
    right_ranks = [ranks_by_b[idx][-1] for idx in selected_indices]
    left_y = spread_offsets(left_ranks, spread * 0.048)
    right_y = spread_offsets(right_ranks, spread * 0.048)

    for pos, idx in enumerate(selected_indices):
        color, marker = LINE_STYLES[pos % len(LINE_STYLES)]
        ax2.plot(
            B_VALUES,
            ranks_by_b[idx],
            color=color,
            marker=marker,
            markersize=5.8,
            linewidth=1.9,
            label=short_doc_label(docs[idx]),
        )
        # Label peringkat di b = 0.00 (kiri) & b = 1.00 (kanan)
        ax2.text(
            B_VALUES[0] - 0.025,
            left_y[pos],
            f"#{left_ranks[pos]}",
            color=color,
            fontsize=8.0,
            fontweight="bold",
            ha="right",
            va="center",
        )
        ax2.text(
            B_VALUES[-1] + 0.025,
            right_y[pos],
            f"#{right_ranks[pos]}",
            color=color,
            fontsize=8.0,
            fontweight="bold",
            ha="left",
            va="center",
        )

    ax2.axvline(DEFAULT_B, color="#7f8c8d", linestyle="--", linewidth=1.1, zorder=1)
    ax2.set_xlim(-0.15, 1.16)
    ax2.set_ylim(-max(4, spread * 0.06), spread * 1.24)
    ax2.invert_yaxis()
    ax2.set_xticks(B_VALUES)
    ax2.text(
        DEFAULT_B + 0.02,
        spread * 1.17,
        f"default\nb = {DEFAULT_B}",
        fontsize=7.8,
        color="#555555",
        va="bottom",
    )
    ax2.set_xlabel(f"Parameter Normalisasi Panjang (b), k1 = {DEFAULT_K1} tetap")
    ax2.set_ylabel("Peringkat Dokumen (lebih kecil = lebih tinggi)")
    ax2.set_title(f"(b) Pergeseran Peringkat terhadap b ('{query}')", pad=10)
    ax2.legend(loc="lower left", fontsize=7.9, frameon=True, facecolor="white", edgecolor="#dddddd")
    clean_axes(ax2, axis="both")

    fig.tight_layout(w_pad=2.4)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=220, bbox_inches="tight")
    plt.close(fig)
    print(f"Tersimpan: {out_path}")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Buat grafik distribusi korpus dan sensitivitas Okapi BM25."
    )
    parser.add_argument(
        "--query",
        default=DEFAULT_QUERY,
        help=f"Kata kunci untuk grafik sensitivitas BM25 (default: '{DEFAULT_QUERY}').",
    )
    parser.add_argument(
        "--out",
        default=str(OUTPUT_DIR),
        help="Folder tempat menyimpan gambar PNG.",
    )
    args = parser.parse_args()

    out_dir = Path(args.out)
    setup_style()
    docs = load_corpus()
    if not docs:
        raise RuntimeError("Korpus kosong. Pastikan folder dokumen/ berisi file yang valid.")

    plot_corpus_overview(docs, out_dir / "distribusi_korpus.png")
    plot_bm25_sensitivity(docs, args.query, out_dir / "sensitivitas_bm25.png")
    print("Selesai! Kedua grafik siap dipakai di laporan.")


if __name__ == "__main__":
    main()
