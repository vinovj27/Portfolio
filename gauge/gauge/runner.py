"""Runs systems over a golden set, compares configurations and tunes thresholds on the dev split only."""
import itertools
from datetime import datetime, timezone

from . import metrics
from .dataset import Case
from .systems import CompassSystem, System


def evaluate(system: System, cases: list[Case]) -> dict:
    results = [metrics.case_result(c, system.run(c.question)) for c in cases]
    return {
        "system": system.name,
        "params": getattr(system, "params", {}),
        "summary": metrics.summarize(results),
        "splits": {s: metrics.summarize([r for r in results if r["split"] == s]) for s in ("dev", "test")},
        "tags": metrics.by_tag(results),
        "results": results,
    }


def objective(summary: dict) -> float:
    """What tuning optimises: grounded answers, minus wrongly refused questions, plus correct refusals, weighted equally."""
    return (summary["grounded_answer_rate"] or 0) + (summary["abstain_recall"] or 0) - (summary["false_abstain_rate"] or 0)


def sweep(cases: list[Case], base: dict) -> dict:
    dev = [c for c in cases if c.split == "dev"]
    grid = {"lsa_weight": [0.3, 0.6, 1.0], "min_bm25": [3.0, 4.5, 6.0], "min_coverage": [0.34, 0.5, 0.6, 0.67],
            "lead_prior": [0.0, 0.1]}
    trials = []
    for values in itertools.product(*grid.values()):
        params = dict(zip(grid, values))
        system = CompassSystem("trial", **base, **params)
        summary = metrics.summarize([metrics.case_result(c, system.run(c.question)) for c in dev])
        trials.append({"params": params, "objective": round(objective(summary), 4), "summary": summary})
    trials.sort(key=lambda t: (-t["objective"], t["params"]["min_bm25"], t["params"]["lsa_weight"]))
    return {"grid": grid, "best": trials[0], "trials": trials}


def run(cases: list[Case], systems: list[System], dataset_name: str, tuning: dict | None = None) -> dict:
    return {
        "generated": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "dataset": {"name": dataset_name, "cases": len(cases),
                    "dev": sum(c.split == "dev" for c in cases), "test": sum(c.split == "test" for c in cases)},
        "runs": [evaluate(s, cases) for s in systems],
        "tuning": tuning,
    }
