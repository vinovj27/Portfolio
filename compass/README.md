# Compass

An assistant that answers UMBC international students' questions about visas, the I-20, CPT and OPT, travel, housing, campus life and living in the U.S. Every answer comes with its source and the date it was verified. It was built for the questions UMBC's Global Ambassadors hear every day.

**Live demo:** https://vinovj27.github.io/Portfolio/compass/ · **Evaluation report:** https://vinovj27.github.io/Portfolio/gauge/report/

## How it works

```
question ─▶ safety router ─▶ hybrid retrieval ─▶ abstain? ─▶ grounded answer + sources
              │ emergency / detention      BM25 + LSA, typo fix     │ no: answer
              ▼                                                      ▼ yes: hand off to an ambassador / ISSS
          help numbers immediately                         optional: Claude writes the answer from the same sources, with [n] citations
```

- **Knowledge base** (`kb/`): 59 hand-written topics, each with an official source URL and a verified date. Sources are mainly ISSS pages, the State Department, DHS/ICE and the Federal Register. Policy entries cover the December 2025 travel ban, the July 2026 duration-of-status rule (vacated on November 16, 2026), the proposed OPT fee and the November 2026 CPT injunction.
- **Index** (`compass/index.py`): BM25 postings plus a 64-dimension LSA space from a truncated SVD, exported as one JSON file.
- **Retrieval** (`compass/retrieve.py`): linear fusion of BM25 and LSA scores, synonym expansion ("dorm" → housing), a lead-paragraph prior and edit-distance typo correction ("socail security numbr").
- **Answering** (`compass/answer.py`):
  - Crisis and detention messages are routed to help numbers before any retrieval.
  - Low-coverage questions are declined rather than guessed.
  - Immigration answers carry a "confirm with an ISSS advisor" note.
- **Browser runtime** (`engine.js`): a line-for-line port of the Python engine, so the demo runs with no server. A test runs every golden question through both engines and requires identical results.
- **Claude mode**: retrieval picks the sources and Claude writes the answer with inline citations. Use your own API key (kept in the tab only), or deploy `worker/` as a Cloudflare Worker so the key stays server-side.
- **Ambassador desk**: questions Compass could not answer, and answers marked unhelpful, are logged locally and exportable as CSV, so ambassadors know what to add next.

## Run it

```bash
pip install numpy
python -m compass build                      # rebuild data/index.json after editing kb/
python -m compass ask "when can I apply for OPT"
python -m pytest tests                       # includes the Python ↔ JavaScript parity test (needs node)
python -m http.server 8000                   # from the repo root, then open /compass/
```

Quality is measured by [Gauge](../gauge): 96% of questions rank the right source first, and 100% of crisis messages are routed correctly.

*Independent student project, not an official UMBC service. Not legal advice.*
