"""CLI: `python -m compass build` rebuilds the index; `python -m compass ask "question"` answers from it."""
import sys

from . import INDEX_PATH, index, kb, load_retriever, respond


def main(argv: list[str]) -> int:
    if not argv or argv[0] not in {"build", "ask"}:
        print('usage: python -m compass build | ask "question"')
        return 2
    if argv[0] == "build":
        docs = kb.load()
        ix = index.build(docs)
        index.save(ix, INDEX_PATH)
        print(f"indexed {len(docs)} docs, {len(ix['chunks'])} chunks, {len(ix['vocab'])} terms -> {INDEX_PATH}")
        return 0
    ans = respond(load_retriever(), " ".join(argv[1:]))
    print(f"[{ans.route} · confidence {ans.confidence}]\n\n{ans.text}")
    for s in ans.sources:
        print(f"\nSource: {s['title']} · {s['url']} · verified {s['verified']}")
    if ans.note:
        print(f"\n{ans.note}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
