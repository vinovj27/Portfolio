"""System adapters. Gauge evaluates anything that maps a question to a Prediction."""
import sys
import time
from dataclasses import asdict, replace
from pathlib import Path
from typing import Protocol

from .metrics import Prediction

COMPASS_ROOT = Path(__file__).resolve().parents[2] / "compass"


class System(Protocol):
    name: str

    def run(self, question: str) -> Prediction: ...


class CompassSystem:
    """Runs the Compass assistant in-process with a given retrieval configuration."""

    def __init__(self, name: str, **overrides):
        if str(COMPASS_ROOT) not in sys.path:
            sys.path.insert(0, str(COMPASS_ROOT))
        import compass
        self._compass = compass
        self.retriever = compass.load_retriever()
        self.config = replace(compass.Config(), **overrides)
        self.name = name

    @property
    def params(self) -> dict:
        return asdict(self.config)

    def known_docs(self) -> set[str]:
        return {c["doc"] for c in self.retriever.chunks}

    def run(self, question: str) -> Prediction:
        start = time.perf_counter()
        ans = self._compass.respond(self.retriever, question, self.config)
        ms = (time.perf_counter() - start) * 1000
        return Prediction(ans.route, ans.docs, ans.text, ms)


PRESETS = {
    "bm25": dict(mode="bm25", expand=False, fuzzy=False),
    "bm25+expand": dict(mode="bm25", expand=True, fuzzy=False),
    "lsa": dict(mode="lsa", expand=True, fuzzy=False),
    "hybrid-rrf": dict(mode="hybrid", fusion="rrf", expand=True, fuzzy=False),
    "hybrid": dict(mode="hybrid", fusion="linear", expand=True, fuzzy=False),
    "hybrid+fuzzy": dict(mode="hybrid", fusion="linear", expand=True, fuzzy=True),
}
