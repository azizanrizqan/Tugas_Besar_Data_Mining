"""
Implementasi rule-based Porter Stemmer Bahasa Indonesia (Tala, 2003).

Tahapan:
1. Hapus partikel infleksional (-kah, -lah, -tah, -pun).
2. Hapus kata ganti kepunyaan (-ku, -mu, -nya).
3. Hapus awalan orde pertama (meng-, meny-, men-, mem-, me-, peng-, peny-, pen-, pem-, pe-, di-, ke-, se-).
4. Jika awalan orde pertama dihapus:
   a. Hapus akhiran derivasional (-kan, -an, -i) dengan aturan pasangan terlarang.
   b. Hapus awalan orde kedua (ber-, bel-, be-, per-, pel-, ter-, te-).
5. Jika awalan orde pertama tidak dihapus:
   a. Hapus awalan orde kedua terlebih dahulu.
   b. Hapus akhiran derivasional (-kan, -an, -i) dengan aturan pasangan terlarang.

Catatan: Karena bersifat rule-based murni tanpa kamus kata dasar, beberapa kata
serapan (mis. "informasi" -> "informas") tetap mengalami pemotongan akhiran.
Selama query dan dokumen diproses dengan stemmer yang sama, pencocokan tetap konsisten.
"""

import re

VOWELS = frozenset("aiueo")

PARTICLES = ("kah", "lah", "tah", "pun")
POSSESSIVES = ("ku", "mu", "nya")
DERIVATIONAL_SUFFIXES = ("kan", "an", "i")

# Pasangan awalan-akhiran terlarang menurut aturan morfologi Tala (2003)
FORBIDDEN_PREFIX_SUFFIX = {
    "be": {"i"},
    "di": {"an"},
    "ke": {"i", "kan"},
    "me": {"an"},
    "se": {"i", "kan"},
    "te": {"an"},
}

BE_TE_REGEX = re.compile(r"^[bcdfghjklmnpqrstvwxyz]er[bcdfghjklmnpqrstvwxyz]")


def hitung_vokal(word: str) -> int:
    """Menghitung jumlah huruf vokal sebagai pendekatan jumlah suku kata (measure)."""
    return sum(1 for ch in word if ch in VOWELS)


def _valid_stem(candidate: str) -> bool:
    """Memastikan sisa kata hasil pemotongan masih layak (minimal 3 huruf & 2 vokal)."""
    return len(candidate) >= 3 and hitung_vokal(candidate) >= 2


def _remove_particle(word: str) -> tuple[str, str | None]:
    if hitung_vokal(word) <= 2:
        return word, None
    for part in PARTICLES:
        if word.endswith(part):
            cand = word[: -len(part)]
            if _valid_stem(cand):
                return cand, f"hapus partikel -{part}"
    return word, None


def _remove_possessive(word: str) -> tuple[str, str | None]:
    if hitung_vokal(word) <= 2:
        return word, None
    for poss in POSSESSIVES:
        if word.endswith(poss):
            cand = word[: -len(poss)]
            if _valid_stem(cand):
                return cand, f"hapus kepunyaan -{poss}"
    return word, None


def _remove_first_order_prefix(word: str) -> tuple[str, str | None, str | None]:
    """Mengembalikan (kata_hasil, kelompok_prefiks, label_aturan)."""
    if len(word) < 5 or hitung_vokal(word) <= 2:
        return word, None, None

    # Keluarga awalan me-
    if word.startswith("meng") and len(word) > 4:
        nxt = word[4]
        if nxt in VOWELS or nxt in "ghqk":
            cand = word[4:]
            if _valid_stem(cand):
                return cand, "me", "hapus awalan meng-"

    if word.startswith("meny") and len(word) > 4 and word[4] in VOWELS:
        cand = "s" + word[4:]
        if _valid_stem(cand):
            return cand, "me", "ganti meny- -> s"

    if word.startswith("men") and len(word) > 3:
        nxt = word[3]
        if nxt in "cdjz":
            cand = word[3:]
            if _valid_stem(cand):
                return cand, "me", "hapus awalan men-"
        elif nxt in VOWELS:
            cand = "t" + word[3:]
            if _valid_stem(cand):
                return cand, "me", "ganti men- -> t"

    if word.startswith("mem") and len(word) > 3:
        nxt = word[3]
        if nxt in "bfpv":
            cand = word[3:]
            if _valid_stem(cand):
                return cand, "me", "hapus awalan mem-"
        elif nxt in VOWELS or nxt == "r":
            cand = "p" + word[3:]
            if _valid_stem(cand):
                return cand, "me", "ganti mem- -> p"

    if word.startswith("me") and len(word) > 2 and word[2] in "lmnrwy":
        cand = word[2:]
        if _valid_stem(cand):
            return cand, "me", "hapus awalan me-"

    # Keluarga awalan pe-
    if word.startswith("peng") and len(word) > 4:
        nxt = word[4]
        if nxt in VOWELS or nxt in "ghqk":
            cand = word[4:]
            if _valid_stem(cand):
                return cand, "pe", "hapus awalan peng-"

    if word.startswith("peny") and len(word) > 4 and word[4] in VOWELS:
        cand = "s" + word[4:]
        if _valid_stem(cand):
            return cand, "pe", "ganti peny- -> s"

    if word.startswith("pen") and len(word) > 3:
        nxt = word[3]
        if nxt in "cdjz":
            cand = word[3:]
            if _valid_stem(cand):
                return cand, "pe", "hapus awalan pen-"
        elif nxt in VOWELS:
            cand = "t" + word[3:]
            if _valid_stem(cand):
                return cand, "pe", "ganti pen- -> t"

    if word.startswith("pem") and len(word) > 3:
        nxt = word[3]
        if nxt in "bfpv":
            cand = word[3:]
            if _valid_stem(cand):
                return cand, "pe", "hapus awalan pem-"
        elif nxt in VOWELS or nxt == "r":
            cand = "p" + word[3:]
            if _valid_stem(cand):
                return cand, "pe", "ganti pem- -> p"

    if (
        word.startswith("pe")
        and len(word) > 4
        and word[2] in "lwy"
        and not word.startswith("pelajar")
    ):
        cand = word[2:]
        if _valid_stem(cand):
            return cand, "pe", "hapus awalan pe-"

    # Awalan di-, ke-, se-
    for pref in ("di", "ke", "se"):
        if word.startswith(pref):
            cand = word[2:]
            if _valid_stem(cand):
                return cand, pref, f"hapus awalan {pref}-"

    return word, None, None


def _remove_second_order_prefix(word: str) -> tuple[str, str | None, str | None]:
    if len(word) < 5 or hitung_vokal(word) <= 2:
        return word, None, None

    if word.startswith("ber"):
        cand = word[3:]
        if _valid_stem(cand):
            return cand, "be", "hapus awalan ber-"

    if word.startswith("belajar"):
        cand = word[3:]
        if _valid_stem(cand):
            return cand, "be", "hapus awalan bel-"

    if word.startswith("be") and BE_TE_REGEX.match(word[2:]):
        cand = word[2:]
        if _valid_stem(cand):
            return cand, "be", "hapus awalan be-"

    if word.startswith("per"):
        cand = word[3:]
        if _valid_stem(cand):
            return cand, "pe", "hapus awalan per-"

    if word.startswith("pelajar"):
        cand = word[3:]
        if _valid_stem(cand):
            return cand, "pe", "hapus awalan pel-"

    if word.startswith("ter"):
        cand = word[3:]
        if _valid_stem(cand):
            return cand, "te", "hapus awalan ter-"

    if word.startswith("te") and BE_TE_REGEX.match(word[2:]):
        cand = word[2:]
        if _valid_stem(cand):
            return cand, "te", "hapus awalan te-"

    return word, None, None


def _remove_derivational_suffix(word: str, prefix_group: str | None) -> tuple[str, str | None]:
    forbidden = FORBIDDEN_PREFIX_SUFFIX.get(prefix_group, set()) if prefix_group else set()
    for suf in DERIVATIONAL_SUFFIXES:
        if suf in forbidden:
            continue
        if word.endswith(suf):
            cand = word[: -len(suf)]
            if _valid_stem(cand):
                return cand, f"hapus akhiran -{suf}"
    return word, None


def stem_word_trace(word: str) -> tuple[str, list[str]]:
    """Melakukan stemming satu kata sekaligus mencatat setiap aturan yang aktif."""
    w = word.lower().strip()
    if len(w) <= 3 or hitung_vokal(w) <= 1:
        return w, []

    rules: list[str] = []

    # Langkah 1: Partikel infleksional
    w, rule = _remove_particle(w)
    if rule:
        rules.append(rule)

    # Langkah 2: Kata ganti kepunyaan
    w, rule = _remove_possessive(w)
    if rule:
        rules.append(rule)

    # Langkah 3: Awalan orde pertama
    w, prefix_group, rule = _remove_first_order_prefix(w)
    if rule:
        rules.append(rule)
        # Langkah 4a: Akhiran derivasional
        w, suf_rule = _remove_derivational_suffix(w, prefix_group)
        if suf_rule:
            rules.append(suf_rule)
        # Langkah 4b: Awalan orde kedua
        w, _, p2_rule = _remove_second_order_prefix(w)
        if p2_rule:
            rules.append(p2_rule)
    else:
        # Langkah 5a: Awalan orde kedua lebih dulu
        w, prefix_group_2, p2_rule = _remove_second_order_prefix(w)
        if p2_rule:
            rules.append(p2_rule)
        # Langkah 5b: Akhiran derivasional
        w, suf_rule = _remove_derivational_suffix(w, prefix_group_2)
        if suf_rule:
            rules.append(suf_rule)

    return w, rules


def stem_word(word: str) -> str:
    """Versi ringkas: hanya mengembalikan kata dasar hasil stemming."""
    stemmed, _ = stem_word_trace(word)
    return stemmed