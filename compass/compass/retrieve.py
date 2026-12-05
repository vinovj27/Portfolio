"""Hybrid retrieval over the exported index: BM25 + LSA fused with reciprocal rank fusion."""
import math
from collections import Counter
from dataclasses import dataclass

from . import text

RRF_K = 60


@dataclass(frozen=True)
class Config:
    mode: str = "hybrid"          # bm25 | lsa | hybrid
    expand: bool = True           # synonym expansion of the query
    fuzzy: bool = True            # correct misspelled query words to the nearest indexed term
    fusion: str = "linear"        # linear (max-normalised scores) | rrf (reciprocal rank fusion)
    lsa_weight: float = 0.6       # weight of the LSA signal in the fusion
    min_bm25: float = 4.5         # abstain below this top BM25 score
    min_coverage: float = 0.5     # abstain below this share of query terms found in the top results
    lead_prior: float = 0.1       # boost for a document's first paragraph, which summarises it


@dataclass
class Hit:
    chunk: dict
    score: float
    bm25: float
    lsa: float


class Retriever:
    def __init__(self, index: dict):
        self.ix = index
        self.col = {t: i for i, t in enumerate(index["vocab"])}
        self.idf = index["idf"]
        self.chunks = index["chunks"]
        self.tf = [{int(k): v for k, v in c["tf"].items()} for c in self.chunks]
        self.k1, self.b = index["params"]["k1"], index["params"]["b"]
        self.avgdl = index["avgdl"]
        self.terms = index["lsa"]["terms"]
        self.docs = index["lsa"]["docs"]

    def bm25(self, qtoks: list[str]) -> list[float]:
        scores = [0.0] * len(self.chunks)
        for t, qf in Counter(qtoks).items():
            j = self.col.get(t)
            if j is None:
                continue
            w = self.idf[j] * (1 + math.log(qf))
            for i, tf in enumerate(self.tf):
                f = tf.get(j)
                if f:
                    norm = f + self.k1 * (1 - self.b + self.b * self.chunks[i]["len"] / self.avgdl)
                    scores[i] += w * f * (self.k1 + 1) / norm
        return scores

    def lsa(self, qtoks: list[str]) -> list[float]:
        dims = len(self.docs[0])
        q = [0.0] * dims
        for t, f in Counter(qtoks).items():
            j = self.col.get(t)
            if j is None:
                continue
            w = (1 + math.log(f)) * self.idf[j]
            row = self.terms[j]
            for d in range(dims):
                q[d] += w * row[d]
        norm = math.sqrt(sum(x * x for x in q))
        if norm == 0:
            return [0.0] * len(self.chunks)
        return [sum(a * b for a, b in zip(q, doc)) / norm for doc in self.docs]

    def correct(self, query: str) -> str:
        words = text.TOKEN_RE.findall(text.fold(query))
        fixed = []
        for w in words:
            if w in text.STOPWORDS or w in text.SYNONYMS or len(w) < 4 or w.isdigit() or text.stem(w) in self.col:
                fixed.append(w)
                continue
            limit = 1 if len(w) < 7 else 2
            best, best_d = w, limit + 1
            for term in self.ix["vocab"]:
                if abs(len(term) - len(w)) > limit or term[0] != w[0]:
                    continue
                d = osa(w, term, limit)
                if d < best_d:
                    best, best_d = term, d
            fixed.append(best)
        return " ".join(fixed)

    def search(self, query: str, cfg: Config = Config(), k: int = 8) -> list[Hit]:
        if cfg.fuzzy:
            query = self.correct(query)
        qtoks = text.query_tokens(query, cfg.expand)
        bm = self.bm25(qtoks)
        ls = self.lsa(qtoks)
        n = len(self.chunks)
        if cfg.mode == "bm25":
            fused = bm
        elif cfg.mode == "lsa":
            fused = ls
        elif cfg.fusion == "rrf":
            rb = rank(bm)
            rl = rank(ls)
            fused = [(1 / (RRF_K + rb[i]) if bm[i] > 0 else 0) + cfg.lsa_weight / (RRF_K + rl[i]) for i in range(n)]
        else:
            top_b = max(bm) or 1.0
            top_l = max(ls) or 1.0
            fused = [bm[i] / top_b + cfg.lsa_weight * max(ls[i], 0.0) / top_l for i in range(n)]
        if cfg.lead_prior:
            fused = [f * (1 + cfg.lead_prior) if self.chunks[i]["id"].endswith("#0") else f for i, f in enumerate(fused)]
        order = sorted(range(n), key=lambda i: (-fused[i], i))[:k]
        return [Hit(self.chunks[i], fused[i], bm[i], ls[i]) for i in order]

    def coverage(self, query: str, hits: list[Hit], fuzzy: bool = False, top: int = 3) -> float:
        """Share of query words found in the top results; a word found only after typo correction counts half."""
        seen = set()
        for h in hits[:top]:
            seen.update(self.col_terms(h.chunk))
        words = [w for w in text.TOKEN_RE.findall(text.apply_phrases(text.fold(query)))
                 if w not in text.STOPWORDS and (len(w) > 1 or w.isdigit())]
        words = list(dict.fromkeys(words))
        if not words:
            return 0.0
        total = 0.0
        for w in words:
            if text.query_groups(w)[0] & seen:
                total += 1
            elif fuzzy:
                fixed = self.correct(w)
                if fixed != w and text.query_groups(fixed) and text.query_groups(fixed)[0] & seen:
                    total += 0.5
        return total / len(words)

    def col_terms(self, chunk: dict) -> set[str]:
        vocab = self.ix["vocab"]
        return {vocab[int(j)] for j in chunk["tf"]}


def osa(a: str, b: str, limit: int) -> int:
    """Optimal string alignment distance (edits incl. adjacent swaps), capped at limit + 1."""
    prev2, prev = None, list(range(len(b) + 1))
    for i in range(1, len(a) + 1):
        cur = [i] + [0] * len(b)
        for j in range(1, len(b) + 1):
            cost = 0 if a[i - 1] == b[j - 1] else 1
            cur[j] = min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + cost)
            if i > 1 and j > 1 and a[i - 1] == b[j - 2] and a[i - 2] == b[j - 1]:
                cur[j] = min(cur[j], prev2[j - 2] + 1)
        if min(cur) > limit:
            return limit + 1
        prev2, prev = prev, cur
    return prev[-1]


def rank(scores: list[float]) -> list[int]:
    order = sorted(range(len(scores)), key=lambda i: (-scores[i], i))
    r = [0] * len(scores)
    for pos, i in enumerate(order, 1):
        r[i] = pos
    return r


def docs_of(hits: list[Hit]) -> list[str]:
    out = []
    for h in hits:
        if h.chunk["doc"] not in out:
            out.append(h.chunk["doc"])
    return out
