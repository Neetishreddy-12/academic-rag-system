"""Claim-level citation validation ensuring every factual claim cites an actual retrieved chunk."""

from __future__ import annotations

import re
from typing import Dict, List, Tuple

from app.database.vector_store import RetrievedChunk
from app.schemas.response import CitationOut

_CIT_TAG_RE = re.compile(r"\[C(\d+)\]")
_PCT_OR_NUM_RE = re.compile(r"\b\d+(?:\.\d+)?%|\b\d+(?:\.\d+)?\s*(?:credits?|marks?|days?)\b", re.IGNORECASE)


def validate_citations(
    answer_text: str,
    retrieved_chunks: List[RetrievedChunk],
) -> Tuple[bool, List[CitationOut], List[str]]:
    """Validate every [C#] citation tag against retrieved chunks and verify numeric grounding."""
    if not answer_text or not retrieved_chunks:
        return False, [], ["Missing answer text or retrieved chunks."]

    chunk_map: Dict[int, RetrievedChunk] = {idx: ch for idx, ch in enumerate(retrieved_chunks, start=1)}
    referenced_indices = [int(m.group(1)) for m in _CIT_TAG_RE.finditer(answer_text)]
    errors: List[str] = []

    if not referenced_indices:
        errors.append("Answer contains no explicit [C#] citations.")
        return False, [], errors

    valid_citations: List[CitationOut] = []
    seen_chunk_ids: set[str] = set()

    for ref_idx in referenced_indices:
        if ref_idx not in chunk_map:
            errors.append(f"Fabricated or out-of-range citation tag [C{ref_idx}].")
            continue
        ch = chunk_map[ref_idx]
        if ch.chunk_id not in seen_chunk_ids:
            seen_chunk_ids.add(ch.chunk_id)
            excerpt = ch.content[:320].strip() + ("..." if len(ch.content) > 320 else "")
            valid_citations.append(
                CitationOut(
                    document=ch.document_title,
                    document_id=ch.document_id,
                    page=ch.page_number,
                    section=ch.section,
                    chunk_id=ch.chunk_id,
                    source_url=ch.source_url,
                    version=ch.version,
                    effective_from=ch.effective_from,
                    effective_to=ch.effective_to,
                    excerpt=excerpt,
                    validation_status="valid",
                )
            )

    if errors:
        return False, valid_citations, errors

    # Verify numbers/percentages mentioned in answer appear in at least one cited chunk
    cited_corpus = " ".join(chunk_map[i].content for i in referenced_indices if i in chunk_map).lower()
    for num_match in _PCT_OR_NUM_RE.findall(answer_text):
        token = num_match.lower().strip()
        num_only = re.match(r"\d+(?:\.\d+)?", token).group(0)
        if token not in cited_corpus and num_only not in cited_corpus:
            errors.append(f"Unverified numeric claim '{num_match}' not found in cited chunks.")

    return len(errors) == 0, valid_citations, errors
