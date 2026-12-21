"""
Implementasi algoritma temu balik informasi Okapi BM25.

Rumus (Robertson & Zaragoza, varian IDF + 1 agar selalu non-negatif):
    IDF(q)     = ln( (N - df(q) + 0.5) / (df(q) + 0.5) + 1 )
    TF_norm    = (tf(q, D) * (k1 + 1)) / (tf(q, D) + k1 * (1 - b + b * (|D| / avgdl)))
    BM25(D, Q) = sum_{q in Q} tf(q, Q) * IDF(q) * TF_norm(q, D)
"""

from collections import Counter
import math


class BM25Retriever:
    def __init__(self, documents: list[dict], k1: float = 1.5, b: float = 0.75) -> None:
        self.documents = documents
        self.k1 = float(k1)
        self.b = float(b)
        self.n_docs = len(documents)

        self.doc_term_freqs: list[Counter] = []
        self.doc_lengths: list[int] = []
        df_counter: Counter = Counter()

        for doc in documents:
            counter: Counter = doc["prep"]["stem_counter"]
            dl = doc["prep"]["total_stemmed"]
            self.doc_term_freqs.append(counter)
            self.doc_lengths.append(dl)
            for term in counter.keys():
                df_counter[term] += 1

        self.df: dict[str, int] = dict(df_counter)
        self.avgdl: float = (sum(self.doc_lengths) / self.n_docs) if self.n_docs > 0 else 0.0

    def idf(self, term: str) -> float:
        df_q = self.df.get(term, 0)
        return math.log(((self.n_docs - df_q + 0.5) / (df_q + 0.5)) + 1.0)

    def search(self, query_tokens: list[str]) -> dict:
        """Menghitung skor kemiripan BM25 antara query dan SETIAP dokumen dalam korpus."""
        q_counter = Counter(query_tokens)
        unique_q_terms = list(q_counter.keys())

        query_terms_info = [
            {
                "term": term,
                "qtf": q_counter[term],
                "df": self.df.get(term, 0),
                "idf": self.idf(term),
            }
            for term in unique_q_terms
        ]

        results: list[dict] = []
        for idx, doc in enumerate(self.documents):
            tf_counter = self.doc_term_freqs[idx]
            dl = self.doc_lengths[idx]
            dl_ratio = (dl / self.avgdl) if self.avgdl > 0 else 0.0

            total_score = 0.0
            matched_terms = 0
            breakdown: list[dict] = []

            for info in query_terms_info:
                term = info["term"]
                qtf = info["qtf"]
                idf_val = info["idf"]
                tf_doc = tf_counter.get(term, 0)

                if tf_doc > 0 and self.avgdl > 0:
                    matched_terms += 1
                    denom = tf_doc + self.k1 * (1.0 - self.b + self.b * dl_ratio)
                    tf_norm = (tf_doc * (self.k1 + 1.0)) / denom
                    contrib = qtf * idf_val * tf_norm
                else:
                    denom = self.k1 * (1.0 - self.b + self.b * dl_ratio) if self.avgdl > 0 else 0.0
                    tf_norm = 0.0
                    contrib = 0.0

                total_score += contrib
                breakdown.append(
                    {
                        "term": term,
                        "qtf": qtf,
                        "tf_doc": tf_doc,
                        "df": info["df"],
                        "idf": idf_val,
                        "dl_ratio": dl_ratio,
                        "denom": denom,
                        "tf_norm": tf_norm,
                        "contribution": contrib,
                    }
                )

            results.append(
                {
                    "doc_index": idx,
                    "filename": doc["filename"],
                    "rel_path": doc["rel_path"],
                    "folder": doc["folder"],
                    "ext": doc["ext"],
                    "doc_len": dl,
                    "matched_terms": matched_terms,
                    "score": total_score,
                    "breakdown": breakdown,
                }
            )

        results.sort(key=lambda r: (-r["score"], -r["matched_terms"], r["filename"].lower()))
        for rank, item in enumerate(results, start=1):
            item["rank"] = rank

        return {
            "corpus_stats": {
                "N": self.n_docs,
                "avgdl": self.avgdl,
                "k1": self.k1,
                "b": self.b,
            },
            "query_terms_info": query_terms_info,
            "results": results,
        }

    @staticmethod
    def format_manual_calculation(doc_result: dict, corpus_stats: dict) -> str:
        """Menghasilkan rincian hitung manual Okapi BM25 siap salin ke makalah."""
        n = corpus_stats["N"]
        avgdl = corpus_stats["avgdl"]
        k1 = corpus_stats["k1"]
        b = corpus_stats["b"]
        dl = doc_result["doc_len"]
        dl_ratio = (dl / avgdl) if avgdl > 0 else 0.0

        lines = [
            f"**Dokumen:** `{doc_result['rel_path']}` (Peringkat #{doc_result['rank']})",
            f"- $N = {n}$, $\\text{{avgdl}} = {avgdl:.4f}$, $|D| = {dl}$, $\\frac{{|D|}}{{\\text{{avgdl}}}} = {dl_ratio:.4f}$",
            f"- Parameter: $k_1 = {k1}$, $b = {b}$",
            "",
        ]

        sum_terms = []
        for row in doc_result["breakdown"]:
            t = row["term"]
            df = row["df"]
            tf = row["tf_doc"]
            qtf = row["qtf"]
            idf = row["idf"]
            denom = row["denom"]
            tf_norm = row["tf_norm"]
            contrib = row["contribution"]

            lines.append(f"**Term `{t}`** ($\\text{{qtf}}={qtf}$, $\\text{{df}}={df}$, $\\text{{tf}}={tf}$):")
            lines.append(
                f"- $\\text{{IDF}}(\\text{{{t}}}) = \\ln\\left(\\frac{{{n} - {df} + 0.5}}{{{df} + 0.5}} + 1\\right) = {idf:.4f}$"
            )
            if tf > 0:
                lines.append(
                    f"- $\\text{{TF\\_norm}} = \\frac{{{tf} \\times ({k1} + 1)}}{{{tf} + {k1} \\times (1 - {b} + {b} \\times {dl_ratio:.4f})}} = \\frac{{{tf * (k1 + 1):.4f}}}{{{denom:.4f}}} = {tf_norm:.4f}$"
                )
            else:
                lines.append("- $\\text{TF\\_norm} = 0$ (term tidak muncul pada dokumen ini)")
            lines.append(
                f"- Kontribusi $= {qtf} \\times {idf:.4f} \\times {tf_norm:.4f} = \\mathbf{{{contrib:.4f}}}$"
            )
            lines.append("")
            sum_terms.append(f"{contrib:.4f}")

        expr = " + ".join(sum_terms) if sum_terms else "0"
        lines.append(f"**Total Skor BM25:** ${expr} = \\mathbf{{{doc_result['score']:.4f}}}$")
        return "\n".join(lines)