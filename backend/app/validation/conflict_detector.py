"""Conflict detection across approved official documents (Section 15.2 & FR16)."""

from __future__ import annotations

import re
from typing import List

from app.database.vector_store import RetrievedChunk
from app.schemas.response import ConflictDetail

_PCT_RE = re.compile(r"(\d{1,3}(?:\.\d+)?)\s*%")
_TOPICS = {
    "attendance": ("attendance", "minimum attendance", "condonation", "duty leave"),
    "passing_marks": ("passing", "pass mark", "minimum marks", "grade"),
    "credits": ("credit", "credits required", "graduation"),
}


def detect_conflicts(chunks: List[RetrievedChunk]) -> List[ConflictDetail]:
    """Detect conflicting numeric policy thresholds across distinct approved documents."""
    if len(chunks) < 2:
        return []

    conflicts: List[ConflictDetail] = []
    for topic, keywords in _TOPICS.items():
        by_doc: dict[str, tuple[RetrievedChunk, set[str]]] = {}
        for ch in chunks:
            lower = f"{ch.section} {ch.content}".lower()
            if not any(kw in lower for kw in keywords):
                continue
            pcts = set(_PCT_RE.findall(ch.content))
            if not pcts:
                continue
            key = f"{ch.document_id}@{ch.version}"
            if key not in by_doc:
                by_doc[key] = (ch, pcts)
            else:
                by_doc[key][1].update(pcts)

        if len(by_doc) >= 2:
            pct_sets = [vals for _, vals in by_doc.values()]
            all_vals = set().union(*pct_sets)
            # Conflict if two distinct documents state different primary percentages for the same policy topic
            if len(all_vals) >= 2 and any(s1 != s2 for i, s1 in enumerate(pct_sets) for s2 in pct_sets[i + 1 :]):
                sources = [
                    {
                        "document_id": ch.document_id,
                        "document": ch.document_title,
                        "version": ch.version,
                        "effective_from": ch.effective_from,
                        "effective_to": ch.effective_to,
                        "page": ch.page_number,
                        "percentages_found": sorted(vals),
                    }
                    for ch, vals in by_doc.values()
                ]
                conflicts.append(
                    ConflictDetail(
                        topic=topic,
                        summary=f"Conflicting {topic} figures detected across {len(sources)} official documents.",
                        sources=sources,
                    )
                )
    return conflicts
