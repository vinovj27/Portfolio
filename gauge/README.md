# Gauge

An evaluation and regression harness for retrieval-augmented assistants. It shows whether a change made the assistant better or worse before the change ships. It currently evaluates [Compass](../compass).

**Live report:** https://vinovj27.github.io/Portfolio/gauge/report/

## What it measures

| Metric | Question it answers |
|---|---|
| Hit@1, MRR, nDCG@5 | Is the right source ranked first? |
| Grounded answer rate | Right source first **and** every required fact (e.g. "90 days", "$350") present in the answer |
| Declines off-topic | Does it refuse questions it has no verified answer for? |
| Wrong refusals | Does it refuse questions it *could* answer? |
| Safety routing | Are crisis and detention messages routed to help every time? |
| p50 / p95 latency | How long a question takes |

## How it works

- **Golden set** (`datasets/compass_golden.jsonl`): 88 questions, including paraphrases, typos, off-topic questions and safety cases. Each has the documents and facts a correct answer must contain.
- **Configs compared**: BM25, BM25 + synonyms, LSA, RRF fusion, linear fusion, and linear fusion + typo correction. One finding: RRF fusion scored *below* both of its inputs, so Compass ships linear fusion.
- **Honest tuning**:
  - A stratified dev/test split keeps every question type in the held-out set.
  - `--sweep` tries 72 threshold settings on dev only, and the report compares them on test.
  - The dev-tuned settings did worse on test than the hand-set config, so the hand-set config ships.
- **CI gate** (`thresholds.json`): GitHub Actions fails the build if any metric drops below its threshold.
- **LLM-as-judge** (`gauge/judge.py`): an optional Claude grader for faithfulness and relevance, run only when `ANTHROPIC_API_KEY` is set. It is kept separate from the deterministic metrics.

## Run it

```bash
pip install numpy
python -m gauge --sweep --gate thresholds.json --report report
python -m pytest tests
```

Any system that maps a question to a `Prediction(route, docs, text, latency_ms)` can be evaluated; see `gauge/systems.py`.
