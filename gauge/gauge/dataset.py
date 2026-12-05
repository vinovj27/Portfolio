"""Golden datasets: JSONL cases with expected documents, required phrases and expected routes."""
import hashlib
import json
from dataclasses import dataclass, replace
from pathlib import Path


@dataclass(frozen=True)
class Case:
    id: str
    question: str
    expect_docs: tuple[str, ...] = ()
    must_include: tuple[str, ...] = ()
    expect_route: str = "answer"
    tags: tuple[str, ...] = ()
    split: str = "dev"

    @property
    def answerable(self) -> bool:
        return self.expect_route == "answer"


def assign_splits(cases: list[Case], test_share: float = 0.3) -> list[Case]:
    """Deterministic, stratified dev/test split: every route type is represented in the held-out test set."""
    test = set()
    for route in sorted({c.expect_route for c in cases}):
        group = sorted((c for c in cases if c.expect_route == route),
                       key=lambda c: hashlib.sha1(c.id.encode()).hexdigest())
        test.update(c.id for c in group[:max(1, round(len(group) * test_share))])
    return [replace(c, split="test" if c.id in test else "dev") for c in cases]


def load(path: Path) -> list[Case]:
    cases = []
    for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        raw = json.loads(line)
        case = Case(id=raw["id"], question=raw["question"], expect_docs=tuple(raw.get("expect_docs", ())),
                    must_include=tuple(raw.get("must_include", ())), expect_route=raw.get("expect_route", "answer"),
                    tags=tuple(raw.get("tags", ())))
        if case.answerable and not case.expect_docs:
            raise ValueError(f"{path.name}:{n} answerable case {case.id} has no expect_docs")
        cases.append(case)
    ids = [c.id for c in cases]
    if len(ids) != len(set(ids)):
        raise ValueError(f"{path.name}: duplicate case ids")
    return assign_splits(cases)


def validate(cases: list[Case], known_docs: set[str]) -> list[str]:
    return [f"{c.id}: unknown doc '{d}'" for c in cases for d in c.expect_docs if d not in known_docs]
