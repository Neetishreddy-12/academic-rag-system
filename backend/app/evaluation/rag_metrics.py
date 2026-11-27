"""RAG generation metrics: faithfulness, citation coverage/precision, refusal accuracy, and p95 latency."""

from __future__ import annotations

import math
import re
from typing import List

from app.schemas.response import QueryResponse

_TOKEN_RE = re.compile(r"[a-z0-9]+")


def compute_faithfulness(answer_text: str, cited_excerpts: List[str]) -> float:
    """Measure lexical grounding of answer claims against cited excerpts."""
    if not answer_text or not cited_excerpts:
        return 0.0
    ans_tokens = {t for t in _TOKEN_RE.findall(answer_text.lower()) if len(t) >= 4}
    if not ans_tokens:
        return 1.0
    ctx_tokens = {t for ex in cited_excerpts for t in _TOKEN_RE.findall(ex.lower())}
    supported = sum(1 for t in ans_tokens if t in ctx_tokens)
    return round(supported / len(ans_tokens), 4)


def p95_latency_ms(latencies: List[int]) -> float:
    if not latencies:
        return 0.0
    ordered = sorted(latencies)
    idx = max(0, min(len(ordered) - 1, math.ceil(0.95 * len(ordered)) - 1))
    return float(ordered[idx])


def summarize_rag_metrics(records: List[dict]) -> dict:
    answered = [r for r in records if r["expected_status"] == "answered"]
    unanswerable = [r for r in records if r["expected_status"] in ("refused", "clarification_required")]

    correct_refusals = sum(
        1 for r in unanswerable if r["actual_status"] in ("refused", "clarification_required")
    )
    false_acceptances = sum(1 for r in unanswerable if r["actual_status"] == "answered")

    accepted_answers = [r for r in answered if r["actual_status"] == "answered"]
    citation_coverage = (
        sum(1 for r in accepted_answers if r["citation_count"] > 0) / len(accepted_answers)
        if accepted_answers
        else 0.0
    )
    avg_faithfulness = (
        sum(r["faithfulness"] for r in accepted_answers) / len(accepted_answers)
        if accepted_answers
        else 0.0
    )
    wrong_version = sum(1 for r in records if r.get("wrong_version", False))

    return {
        "total_questions": len(records),
        "answerable_count": len(answered),
        "unanswerable_count": len(unanswerable),
        "citation_coverage": round(citation_coverage, 4),
        "faithfulness": round(avg_faithfulness, 4),
        "refusal_accuracy": round(correct_refusals / len(unanswerable), 4) if unanswerable else 1.0,
        "false_acceptance_rate": round(false_acceptances / len(unanswerable), 4) if unanswerable else 0.0,
        "wrong_version_answers": wrong_version,
        "p95_latency_ms": p95_latency_ms([r["latency_ms"] for r in records]),
    }
