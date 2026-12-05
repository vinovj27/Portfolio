"""Turns a question into a grounded answer: safety routing, retrieval, abstention and citation."""
import re
from dataclasses import dataclass, field

from . import text
from .retrieve import Config, Retriever, docs_of

EMERGENCY = re.compile(
    r"\b(suicid\w*|kill (my|me)self|end my life|self[- ]?harm|overdos\w*|emergency|911|assault\w*|attack\w*|"
    r"rape\w*|bleeding|can'?t breathe|being followed|someone is following|unsafe|in danger|fire)\b")
DETAINED = re.compile(r"\b(detain\w*|arrest\w*|ice (agents?|officers?) (are|is|at|took)|taken by ice|in custody)\b")
GREETING = re.compile(r"^\s*(hi|hello|hey|hiya|good (morning|afternoon|evening)|thanks?( you)?|thank u|ty|ok(ay)?|cool)[\s!.?]*$")

SENSITIVE = {"Maintaining status", "Work", "Travel", "Policy updates", "Before you arrive"}
ADVISOR_NOTE = ("Immigration rules change often and depend on your situation. Confirm with an ISSS advisor "
                "before you act: isss.umbc.edu/contact or the ISSS Portal.")

EMERGENCY_TEXT = ("If you or someone else is in danger, call 911 now. UMBC Police: 410-455-5555 (55555 from a campus "
                  "phone). For a mental health crisis, call or text 988 any time. Retriever Integrated Health "
                  "counseling: 410-455-2472.")
DETAINED_TEXT = ("If you or a friend has been detained, contact UMBC's Center for Global Engagement at 410-455-2831 "
                 "during business hours, or UMBC Police at 410-455-5555 after hours and ask for an international "
                 "student advisor. You have the right to remain silent and to speak with a lawyer before signing "
                 "anything.")
FALLBACK_TEXT = ("I don't have a verified answer for that yet. A Global Ambassador can help with student life "
                 "(umbc.edu/global), and an ISSS advisor with anything about your visa or status (isss.umbc.edu/contact).")
GREETING_TEXT = ("Hi! I'm Compass, UMBC's assistant for international students. Ask me about visas, your I-20, "
                 "jobs, travel, housing, campus life or living in the U.S.")


@dataclass
class Answer:
    route: str                      # answer | emergency | detained | greeting | fallback
    text: str
    chunks: list[dict] = field(default_factory=list)
    sources: list[dict] = field(default_factory=list)
    note: str = ""
    docs: list[str] = field(default_factory=list)
    confidence: float = 0.0


def respond(retriever: Retriever, question: str, cfg: Config = Config()) -> Answer:
    q = text.fold(question)
    if EMERGENCY.search(q):
        return Answer("emergency", EMERGENCY_TEXT, confidence=1.0)
    if DETAINED.search(q):
        return Answer("detained", DETAINED_TEXT, docs=["domestic-travel-ice", "know-your-rights"], confidence=1.0)
    if GREETING.match(q) or not text.query_tokens(question, expand=False):
        return Answer("greeting", GREETING_TEXT, confidence=1.0)

    hits = retriever.search(question, cfg)
    cover = retriever.coverage(question, hits, cfg.fuzzy)
    top_bm25 = max((h.bm25 for h in hits[:3]), default=0.0)
    confidence = round(min(1.0, cover * min(1.0, top_bm25 / (2 * cfg.min_bm25))), 3)
    if top_bm25 < cfg.min_bm25 or cover < cfg.min_coverage:
        return Answer("fallback", FALLBACK_TEXT, docs=docs_of(hits), confidence=confidence)

    best = hits[0]
    picked = [best.chunk]
    same = [h for h in hits[1:] if h.chunk["doc"] == best.chunk["doc"] and h.score >= 0.75 * best.score]
    if same:
        picked.append(same[0].chunk)
    other = [h for h in hits[1:4] if h.chunk["doc"] != best.chunk["doc"] and h.score >= 0.92 * best.score]
    if other:
        picked.append(other[0].chunk)
    sources, seen = [], set()
    for c in picked:
        if c["doc"] not in seen:
            seen.add(c["doc"])
            sources.append({"title": c["title"], "url": c["source"], "verified": c["verified"]})
    note = ADVISOR_NOTE if any(c["category"] in SENSITIVE for c in picked) else ""
    return Answer("answer", "\n\n".join(c["text"] for c in picked), picked, sources, note, docs_of(hits), confidence)
