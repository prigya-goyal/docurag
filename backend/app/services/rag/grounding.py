"""
Grounding / confidence scoring.

This intentionally does NOT pretend to be a calibrated probability. It's a
transparent heuristic over retrieval signals, mapped to HIGH/MEDIUM/LOW so
users get an honest, interpretable signal rather than a fake precise number.

Score inputs:
  - top reranker score (or hybrid score if reranker disabled)
  - number of distinct supporting sources
  - whether the model itself emitted the "not found" phrase
  - whether every number in the answer appears in the retrieved text
"""
from __future__ import annotations

import re

NOT_FOUND_PHRASE = "I couldn't find sufficient information about this in the uploaded documents."


# Matches [1] as well as grouped markers like [2, 3]
CITATION_PATTERN = re.compile(r"\[(\d+(?:\s*,\s*\d+)*)\]")


def _cited_numbers(answer: str) -> list[int]:
    """Every excerpt number cited in the answer, in order, repeats included."""
    return [int(n) for group in CITATION_PATTERN.findall(answer) for n in group.split(",")]


def _build_citation(index: int, chunk: dict) -> dict:
    meta = chunk["metadata"]
    score = chunk.get("reranker_score")
    return {
        "index": index,  # the excerpt number the model used in its answer
        "document_id": meta.get("document_id"),
        "filename": meta.get("filename", ""),
        "page_number": meta.get("page_number", 0),
        "section": meta.get("section", ""),
        "chunk_id": chunk["chunk_id"],
        "snippet": chunk["text"][:280],
        "relevance_score": score if score is not None else chunk.get("hybrid_score", 0),
    }


# Thousands separators in both styles: 1,250,000 and 12,50,000
NUMBER_PATTERN = re.compile(r"\d+(?:(?:,\d{2,3})*,\d{3})?(?:\.\d+)?")


def find_numbers(text: str) -> set[str]:
    return {n.replace(",", "") for n in NUMBER_PATTERN.findall(text)}


def unsupported_numbers(chunks: list[dict], answer: str, question: str = "") -> list[str]:
    """Numbers the answer states that appear in neither the retrieved text nor
    the question. Also flags correct sums the model worked out by itself, so
    treat it as "please check", not proof of a mistake."""
    text = CITATION_PATTERN.sub("", answer)
    text = re.sub(r"(?m)^\s*\d+[.)]\s", "", text)  # list numbering: "1. ..."
    allowed = find_numbers(question + " " + " ".join(c["text"] for c in chunks))
    return sorted(find_numbers(text) - allowed)


def compute_grounding(chunks: list[dict], answer: str, question: str = "") -> tuple[str, float, str]:
    """Returns (label, score, reason)."""
    if NOT_FOUND_PHRASE.lower() in answer.lower():
        return "LOW", 0.0, "No retrieved passage sufficiently supports the requested answer."

    if not chunks:
        return "LOW", 0.0, "No chunks were retrieved for this query."

    missing = unsupported_numbers(chunks, answer, question)
    if missing:
        return "LOW", 0.2, f"Check this answer: {', '.join(missing)} not found in the retrieved text."

    top_scores = [c.get("reranker_score") if c.get("reranker_score") is not None else c.get("hybrid_score", 0) for c in chunks]
    top_score = max(top_scores) if top_scores else 0.0
    # normalize reranker scores (roughly -10..10 for MiniLM cross-encoders) into 0..1
    normalized_top = top_score if 0 <= top_score <= 1 else 1 / (1 + pow(2.718281828, -top_score))

    distinct_sources = len({c["metadata"]["document_id"] for c in chunks})
    citation_count = len(_cited_numbers(answer))

    score = 0.55 * normalized_top + 0.25 * min(distinct_sources / 2, 1.0) + 0.20 * min(citation_count / 2, 1.0)
    score = round(min(score, 1.0), 3)

    if score >= 0.66:
        label = "HIGH"
    elif score >= 0.35:
        label = "MEDIUM"
    else:
        label = "LOW"

    reason = (
        f"Top retrieval score {normalized_top:.2f} across {distinct_sources} source(s), "
        f"{citation_count} inline citation(s)."
    )
    return label, score, reason


def extract_citations(chunks: list[dict], answer: str) -> list[dict]:
    """Builds citation objects from the chunks actually used in context.

    Each citation keeps its original excerpt number in `index`, so the UI can
    match [4] in the answer to excerpt 4 even when 2 and 3 were not cited.
    """
    # A refusal has no supporting sources, so don't show any.
    if NOT_FOUND_PHRASE.lower() in answer.lower():
        return []

    cited = set(_cited_numbers(answer))
    citations = [_build_citation(i, c) for i, c in enumerate(chunks, start=1) if i in cited]

    # If the model didn't emit usable citations, fall back to the top chunks so
    # the UI still shows real supporting sources rather than nothing at all.
    return citations or [_build_citation(i, c) for i, c in enumerate(chunks[:3], start=1)]
