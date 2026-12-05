"""Regression gate: fails CI when a run drops below the thresholds checked into the repo."""
import json
from pathlib import Path


def check(summary: dict, thresholds_path: Path) -> list[str]:
    rules = json.loads(thresholds_path.read_text(encoding="utf-8"))
    failures = []
    for metric, rule in rules.items():
        value = summary.get(metric)
        if value is None:
            failures.append(f"{metric}: not reported")
        elif "min" in rule and value < rule["min"]:
            failures.append(f"{metric}: {value} < min {rule['min']}")
        elif "max" in rule and value > rule["max"]:
            failures.append(f"{metric}: {value} > max {rule['max']}")
    return failures
