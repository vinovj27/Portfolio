"""Loads the curated knowledge base: markdown files of @doc blocks, split into paragraph chunks."""
from dataclasses import dataclass, field
from pathlib import Path

KB_DIR = Path(__file__).resolve().parent.parent / "kb"
REQUIRED = ("title", "category", "source", "verified")


@dataclass
class Doc:
    id: str
    title: str
    category: str
    source: str
    verified: str
    paragraphs: list[str] = field(default_factory=list)


@dataclass
class Chunk:
    id: str
    doc: str
    title: str
    category: str
    source: str
    verified: str
    text: str


def parse(text: str, origin: str = "") -> list[Doc]:
    docs, current, meta_done, para = [], None, False, []

    def flush_para():
        if current is not None and para:
            current.paragraphs.append(" ".join(para).strip())
        para.clear()

    for line in text.splitlines():
        if line.startswith("@doc "):
            flush_para()
            current = Doc(id=line[5:].strip(), title="", category="", source="", verified="")
            docs.append(current)
            meta_done = False
            continue
        if current is None:
            continue
        if not meta_done:
            if not line.strip():
                meta_done = True
                continue
            key, _, value = line.partition(":")
            setattr(current, key.strip(), value.strip())
            continue
        if line.strip():
            para.append(line.strip())
        else:
            flush_para()
    flush_para()
    for d in docs:
        missing = [k for k in REQUIRED if not getattr(d, k)]
        if missing or not d.paragraphs:
            raise ValueError(f"{origin}: doc '{d.id}' is missing {missing or 'body'}")
    return docs


def load(kb_dir: Path = KB_DIR) -> list[Doc]:
    docs = []
    for path in sorted(kb_dir.glob("*.md")):
        docs.extend(parse(path.read_text(encoding="utf-8"), path.name))
    ids = [d.id for d in docs]
    dupes = {i for i in ids if ids.count(i) > 1}
    if dupes:
        raise ValueError(f"duplicate doc ids: {sorted(dupes)}")
    return docs


def chunks(docs: list[Doc]) -> list[Chunk]:
    return [Chunk(f"{d.id}#{i}", d.id, d.title, d.category, d.source, d.verified, p)
            for d in docs for i, p in enumerate(d.paragraphs)]
