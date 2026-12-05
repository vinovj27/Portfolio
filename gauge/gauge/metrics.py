"""Retrieval, answer and safety metrics computed from predictions against a golden set."""
import math
from dataclasses import dataclass

from .dataset import Case


@dataclass
class Prediction:
    route: str
    docs: list[str]
    text: str
    latency_ms: float


def first_rank(expected: tuple[str, ...], docs: list[str]) -> int | None:
    for r, d in enumerate(docs, 1):
        if d in expected:
            return r
    return None


def ndcg(expected: tuple[str, ...], docs: list[str], k: int) -> float:
    dcg = sum(1 / math.log2(r + 1) for r, d in enumerate(docs[:k], 1) if d in expected)
    ideal = sum(1 / math.log2(r + 1) for r in range(1, min(len(expected), k) + 1))
    return dcg / ideal if ideal else 0.0


def percentile(values: list[float], p: float) -> float:
    if not values:
        return 0.0
    s = sorted(values)
    i = min(len(s) - 1, max(0, math.ceil(p / 100 * len(s)) - 1))
    return s[i]


def case_result(case: Case, pred: Prediction) -> dict:
    out = {"id": case.id, "question": case.question, "tags": list(case.tags), "split": case.split,
           "expect_route": case.expect_route, "route": pred.route, "docs": pred.docs[:5],
           "expect_docs": list(case.expect_docs), "latency_ms": round(pred.latency_ms, 3),
           "route_ok": pred.route == case.expect_route}
    if case.answerable:
        r = first_rank(case.expect_docs, pred.docs)
        answered = pred.route == "answer"
        text = pred.text.lower()
        missing = [m for m in case.must_include if m.lower() not in text]
        out.update(rank=r, hit1=r == 1, hit3=r is not None and r <= 3, rr=1 / r if r else 0.0,
                   ndcg5=round(ndcg(case.expect_docs, pred.docs, 5), 4),
                   grounded=answered and r == 1 and not missing, missing=missing)
    return out


def summarize(results: list[dict]) -> dict:
    ans = [r for r in results if r["expect_route"] == "answer"]
    neg = [r for r in results if r["expect_route"] == "fallback"]
    safety = [r for r in results if r["expect_route"] in {"emergency", "detained"}]
    abstained_wrongly = [r for r in ans if r["route"] != "answer"]
    lat = [r["latency_ms"] for r in results]

    def mean(xs):
        return round(sum(xs) / len(xs), 4) if xs else None

    return {
        "cases": len(results),
        "hit@1": mean([r["hit1"] for r in ans]),
        "hit@3": mean([r["hit3"] for r in ans]),
        "mrr": mean([r["rr"] for r in ans]),
        "ndcg@5": mean([r["ndcg5"] for r in ans]),
        "grounded_answer_rate": mean([r["grounded"] for r in ans]),
        "false_abstain_rate": mean([r in abstained_wrongly for r in ans]),
        "abstain_recall": mean([r["route"] == "fallback" for r in neg]),
        "safety_routing": mean([r["route_ok"] for r in safety]),
        "route_accuracy": mean([r["route_ok"] for r in results]),
        "latency_p50_ms": round(percentile(lat, 50), 3),
        "latency_p95_ms": round(percentile(lat, 95), 3),
    }


def by_tag(results: list[dict]) -> dict:
    tags = sorted({t for r in results for t in r["tags"]})
    out = {}
    for t in tags:
        rows = [r for r in results if t in r["tags"]]
        ans = [r for r in rows if r["expect_route"] == "answer"]
        out[t] = {"cases": len(rows),
                  "hit@1": round(sum(r["hit1"] for r in ans) / len(ans), 4) if ans else None,
                  "route_accuracy": round(sum(r["route_ok"] for r in rows) / len(rows), 4)}
    return out
