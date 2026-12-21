"""
Pipeline preprocessing teks Bahasa Indonesia:
1. Case Folding
2. Tokenizing
3. Filtering (Stopword Removal + filter panjang kata minimum)
4. Stemming (Porter Bahasa Indonesia / Tala, 2003)
"""

from collections import Counter
from pathlib import Path
import re

from src.stemmer import stem_word_trace

DEFAULT_STOPWORDS_PATH = Path(__file__).resolve().parent / "stopwords_id.txt"

FALLBACK_STOPWORDS = {
    "ada", "adalah", "akan", "apa", "atau", "bagaimana", "bahwa", "bisa",
    "dalam", "dan", "dapat", "dari", "dengan", "di", "ini", "itu", "jika",
    "juga", "karena", "ke", "kepada", "lebih", "maka", "mereka", "oleh",
    "pada", "para", "saat", "saja", "sebagai", "secara", "seperti", "sudah",
    "telah", "tersebut", "tidak", "untuk", "yang",
}


def load_stopwords(filepath: Path | None = None) -> set[str]:
    """Memuat daftar stopword Bahasa Indonesia dari file teks."""
    target = filepath or DEFAULT_STOPWORDS_PATH
    if not target.exists():
        return set(FALLBACK_STOPWORDS)

    words = set()
    for line in target.read_text(encoding="utf-8", errors="ignore").splitlines():
        word = line.strip().lower()
        if word and not word.startswith("#"):
            words.add(word)
    return words or set(FALLBACK_STOPWORDS)


def case_folding(text: str) -> str:
    """Tahap 1: Mengubah seluruh teks menjadi huruf kecil dan merapikan spasi."""
    cleaned = text.lower()
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned


def tokenizing(text: str) -> list[str]:
    """Tahap 2: Memecah teks menjadi token huruf alfabet (membuang angka & tanda baca)."""
    return re.findall(r"[a-z]+", text)


def filtering(
    tokens: list[str], stopwords: set[str], min_len: int = 2
) -> tuple[list[str], list[str]]:
    """
    Tahap 3: Membuang stopword dan token terlalu pendek (< min_len).
    Mengembalikan (token_lolos, token_dibuang).
    """
    kept: list[str] = []
    removed: list[str] = []
    for tok in tokens:
        if len(tok) < min_len or tok in stopwords:
            removed.append(tok)
        else:
            kept.append(tok)
    return kept, removed


def stemming(tokens: list[str]) -> tuple[list[str], list[dict]]:
    """
    Tahap 4: Mengubah setiap token menjadi kata dasar menggunakan Porter Tala (2003).
    Mengembalikan (daftar_kata_dasar, rincian_transformasi_per_token).
    """
    stemmed_tokens: list[str] = []
    records: list[dict] = []

    for tok in tokens:
        root, rules = stem_word_trace(tok)
        stemmed_tokens.append(root)
        records.append(
            {
                "kata_asal": tok,
                "kata_dasar": root,
                "berubah": root != tok,
                "aturan": " -> ".join(rules) if rules else "tidak berubah",
            }
        )

    return stemmed_tokens, records


def preprocess_text(
    text: str, stopwords: set[str] | None = None, min_len: int = 2
) -> dict:
    """Menjalankan seluruh tahap preprocessing dan merangkum hasilnya."""
    sw = stopwords if stopwords is not None else load_stopwords()

    folded = case_folding(text)
    tokens = tokenizing(folded)
    filtered_tokens, removed_tokens = filtering(tokens, sw, min_len=min_len)
    stemmed_tokens, stem_records = stemming(filtered_tokens)
    stem_counter = Counter(stemmed_tokens)

    return {
        "case_folding": folded,
        "tokens": tokens,
        "filtered_tokens": filtered_tokens,
        "removed_tokens": removed_tokens,
        "stemmed_tokens": stemmed_tokens,
        "stem_records": stem_records,
        "stem_counter": stem_counter,
        "total_tokens": len(tokens),
        "total_removed": len(removed_tokens),
        "total_stemmed": len(stemmed_tokens),
        "unique_stems": len(stem_counter),
    }


def summarize_stem_transformations(stem_records: list[dict]) -> list[dict]:
    """Merangkum pasangan (kata_asal -> kata_dasar) unik beserta frekuensinya."""
    counter: Counter[tuple[str, str, bool, str]] = Counter()
    for rec in stem_records:
        key = (rec["kata_asal"], rec["kata_dasar"], rec["berubah"], rec["aturan"])
        counter[key] += 1

    return [
        {
            "kata_sebelum": key[0],
            "kata_dasar": key[1],
            "status": "Berubah" if key[2] else "Tetap",
            "aturan_stemming": key[3],
            "frekuensi": freq,
        }
        for key, freq in counter.most_common()
    ]