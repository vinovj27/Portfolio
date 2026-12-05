"""Builds the search index: BM25 postings plus an LSA (truncated SVD) semantic space, exported as one JSON file."""
import json
import math
from collections import Counter
from pathlib import Path

from dataclasses import asdict

import numpy as np

from . import answer, kb, text
from .retrieve import Config

K1, B = 1.2, 0.75
LSA_DIMS = 64
TITLE_WEIGHT = 2


def chunk_terms(c: kb.Chunk) -> list[str]:
    return text.tokens(c.title) * TITLE_WEIGHT + text.tokens(c.category) + text.tokens(c.text)


def build(docs: list[kb.Doc] | None = None, dims: int = LSA_DIMS) -> dict:
    docs = docs if docs is not None else kb.load()
    chunks = kb.chunks(docs)
    bags = [Counter(chunk_terms(c)) for c in chunks]
    vocab = sorted({t for bag in bags for t in bag})
    col = {t: i for i, t in enumerate(vocab)}
    n = len(chunks)
    df = Counter(t for bag in bags for t in bag)
    idf = [math.log(1 + (n - df[t] + 0.5) / (df[t] + 0.5)) for t in vocab]
    lengths = [sum(bag.values()) for bag in bags]

    tfidf = np.zeros((n, len(vocab)))
    for r, bag in enumerate(bags):
        for t, f in bag.items():
            tfidf[r, col[t]] = (1 + math.log(f)) * idf[col[t]]
    tfidf /= np.linalg.norm(tfidf, axis=1, keepdims=True)
    u, s, vt = np.linalg.svd(tfidf, full_matrices=False)
    k = min(dims, len(s))
    term_proj = vt[:k].T / s[:k]
    doc_vecs = u[:, :k]
    doc_vecs /= np.linalg.norm(doc_vecs, axis=1, keepdims=True)

    return {
        "version": 1,
        "params": {"k1": K1, "b": B, "dims": k},
        "vocab": vocab,
        "idf": [round(x, 4) for x in idf],
        "avgdl": round(sum(lengths) / n, 4),
        "chunks": [
            {"id": c.id, "doc": c.doc, "title": c.title, "category": c.category, "source": c.source,
             "verified": c.verified, "text": c.text, "len": lengths[i],
             "tf": {str(col[t]): f for t, f in sorted(bags[i].items())}}
            for i, c in enumerate(chunks)
        ],
        "lsa": {
            "terms": [[round(float(x), 4) for x in row] for row in term_proj],
            "docs": [[round(float(x), 4) for x in row] for row in doc_vecs],
        },
        "text": {"stopwords": sorted(text.STOPWORDS), "phrases": text.PHRASES, "synonyms": text.SYNONYMS},
        "config": asdict(Config()),
        "router": {
            "emergency": answer.EMERGENCY.pattern, "detained": answer.DETAINED.pattern, "greeting": answer.GREETING.pattern,
            "sensitive": sorted(answer.SENSITIVE), "advisor_note": answer.ADVISOR_NOTE, "emergency_text": answer.EMERGENCY_TEXT,
            "detained_text": answer.DETAINED_TEXT, "fallback_text": answer.FALLBACK_TEXT, "greeting_text": answer.GREETING_TEXT,
        },
        "built": max(d.verified for d in docs),
    }


def save(index: dict, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(index, separators=(",", ":")), encoding="utf-8")
