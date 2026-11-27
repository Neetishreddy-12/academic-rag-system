"""Text cleaning preserving numbers, percentages, course codes, and clause headings."""

from __future__ import annotations

import re
from collections import Counter
from typing import List


_PAGE_NUM_RE = re.compile(r"^\s*(?:page\s*\d+(?:\s*of\s*\d+)?|\d{1,4})\s*$", re.IGNORECASE)
_HYPHEN_WRAP_RE = re.compile(r"([A-Za-z])-\s*\n\s*([A-Za-z])")
_MULTI_SPACE_RE = re.compile(r"[ \t]{2,}")
_MULTI_NEWLINE_RE = re.compile(r"\n{3,}")


def detect_repeated_headers_footers(pages_text: List[str]) -> set[str]:
    """Identify lines that repeat across >= 50% of pages (headers/footers)."""
    if len(pages_text) < 3:
        return set()
    edge_counts: Counter[str] = Counter()
    for text in pages_text:
        lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
        if not lines:
            continue
        candidates = set(lines[:2] + lines[-2:])
        for cand in candidates:
            if len(cand) >= 4:
                edge_counts[cand] += 1
    threshold = max(2, len(pages_text) // 2)
    return {line for line, count in edge_counts.items() if count >= threshold}


def clean_page_text(text: str, repeated_lines: Optional[set[str]] = None) -> str:
    """Clean extracted PDF text while preserving clause numbers, percentages, dates, and course codes."""
    if not text:
        return ""

    text = text.replace("\r\n", "\n").replace("\r", "\n").replace("\x00", "")
    # Fix soft line-wrapped words without disturbing hyphenated course codes like CSE-301
    text = _HYPHEN_WRAP_RE.sub(r"\1\2", text)

    cleaned_lines: List[str] = []
    for raw_line in text.splitlines():
        stripped = raw_line.strip()
        if not stripped:
            cleaned_lines.append("")
            continue
        if _PAGE_NUM_RE.match(stripped):
            continue
        if repeated_lines and stripped in repeated_lines:
            continue
        cleaned_lines.append(_MULTI_SPACE_RE.sub(" ", stripped))

    joined = "\n".join(cleaned_lines)
    return _MULTI_NEWLINE_RE.sub("\n\n", joined).strip()


from typing import Optional  # noqa: E402
