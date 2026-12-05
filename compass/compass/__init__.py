"""Compass: a grounded assistant for UMBC international students."""
import json
from pathlib import Path

from .answer import Answer, respond
from .retrieve import Config, Retriever

INDEX_PATH = Path(__file__).resolve().parent.parent / "data" / "index.json"


def load_retriever(path: Path = INDEX_PATH) -> Retriever:
    return Retriever(json.loads(path.read_text(encoding="utf-8")))


__all__ = ["Answer", "Config", "Retriever", "load_retriever", "respond", "INDEX_PATH"]
