"""Optional LLM-as-judge: grades whether an answer is supported by its sources, using Claude via the Messages API.

Runs only when ANTHROPIC_API_KEY is set; deterministic metrics never depend on it.
"""
import json
import os
import re
import urllib.request

API_URL = "https://api.anthropic.com/v1/messages"
MODEL = os.environ.get("GAUGE_JUDGE_MODEL", "claude-haiku-5-5")

PROMPT = """You grade a student-services assistant. Score how well the ANSWER is supported by the SOURCES and
whether it addresses the QUESTION. Reply with JSON only: {{"supported": 1-5, "relevant": 1-5, "reason": "<one sentence>"}}

QUESTION: {question}

SOURCES:
{sources}

ANSWER:
{answer}"""


def default_transport(payload: dict, key: str) -> dict:
    req = urllib.request.Request(API_URL, data=json.dumps(payload).encode(), method="POST", headers={
        "content-type": "application/json", "x-api-key": key, "anthropic-version": "2023-06-01"})
    with urllib.request.urlopen(req, timeout=60) as resp:
        return json.loads(resp.read())


def grade(question: str, answer: str, sources: list[str], transport=default_transport, key: str | None = None) -> dict:
    key = key or os.environ.get("ANTHROPIC_API_KEY")
    if not key:
        raise RuntimeError("ANTHROPIC_API_KEY is not set")
    payload = {"model": MODEL, "max_tokens": 200, "messages": [{"role": "user", "content": PROMPT.format(
        question=question, sources="\n\n".join(sources), answer=answer)}]}
    reply = transport(payload, key)
    raw = "".join(block.get("text", "") for block in reply.get("content", []))
    match = re.search(r"\{.*\}", raw, re.S)
    if not match:
        raise ValueError(f"judge returned no JSON: {raw[:120]}")
    verdict = json.loads(match.group(0))
    for field in ("supported", "relevant"):
        if not 1 <= int(verdict[field]) <= 5:
            raise ValueError(f"judge score out of range: {verdict}")
    return verdict
