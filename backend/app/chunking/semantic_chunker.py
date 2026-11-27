"""Recursive character & semantic-boundary chunker."""

from __future__ import annotations

import re
from typing import Any, Dict, List

from app.chunking import ChunkItem, approx_token_count, build_chunk_item
from app.ingestion.parser import ParsedPage

_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+")


def _split_large_block(block: str, max_tokens: int, overlap: int) -> List[str]:
    if approx_token_count(block) <= max_tokens:
        return [block]
    sentences = _SENTENCE_SPLIT_RE.split(block)
    pieces: List[str] = []
    current: List[str] = []
    current_tokens = 0

    for sent in sentences:
        s_tok = approx_token_count(sent)
        if s_tok > max_tokens:
            # Fallback word split for overly long tables/lines
            words = sent.split()
            step = max(1, max_tokens - overlap)
            for i in range(0, len(words), step):
                pieces.append(" ".join(words[i : i + max_tokens]))
            continue
        if current_tokens + s_tok > max_tokens and current:
            pieces.append(" ".join(current))
            # Retain trailing overlap sentences
            overlap_buf: List[str] = []
            tok_sum = 0
            for prev in reversed(current):
                pt = approx_token_count(prev)
                if tok_sum + pt <= overlap:
                    overlap_buf.insert(0, prev)
                    tok_sum += pt
                else:
                    break
            current = overlap_buf
            current_tokens = tok_sum
        current.append(sent)
        current_tokens += s_tok

    if current:
        pieces.append(" ".join(current))
    return [p.strip() for p in pieces if p.strip()]


def chunk_semantic(
    pages: List[ParsedPage],
    doc_meta: Dict[str, Any],
    chunk_size: int = 512,
    chunk_overlap: int = 64,
) -> List[ChunkItem]:
    """Paragraph -> newline -> sentence recursive chunking preserving table rows."""
    chunks: List[ChunkItem] = []
    idx = 1
    for page in pages:
        paragraphs = [p.strip() for p in page.text.split("\n\n") if p.strip()]
        buffer: List[str] = []
        buf_tokens = 0

        for para in paragraphs:
            p_tokens = approx_token_count(para)
            if p_tokens > chunk_size:
                if buffer:
                    chunks.append(
                        build_chunk_item(
                            doc_meta=doc_meta,
                            idx=idx,
                            page_number=page.page_number,
                            section=page.section_hint,
                            text="\n\n".join(buffer),
                            strategy="semantic",
                        )
                    )
                    idx += 1
                    buffer, buf_tokens = [], 0
                for sub in _split_large_block(para, chunk_size, chunk_overlap):
                    chunks.append(
                        build_chunk_item(
                            doc_meta=doc_meta,
                            idx=idx,
                            page_number=page.page_number,
                            section=page.section_hint,
                            text=sub,
                            strategy="semantic",
                        )
                    )
                    idx += 1
                continue

            if buf_tokens + p_tokens > chunk_size and buffer:
                chunks.append(
                    build_chunk_item(
                        doc_meta=doc_meta,
                        idx=idx,
                        page_number=page.page_number,
                        section=page.section_hint,
                        text="\n\n".join(buffer),
                        strategy="semantic",
                    )
                )
                idx += 1
                buffer = buffer[-1:] if chunk_overlap > 0 and approx_token_count(buffer[-1]) <= chunk_overlap else []
                buf_tokens = sum(approx_token_count(b) for b in buffer)

            buffer.append(para)
            buf_tokens += p_tokens

        if buffer:
            chunks.append(
                build_chunk_item(
                    doc_meta=doc_meta,
                    idx=idx,
                    page_number=page.page_number,
                    section=page.section_hint,
                    text="\n\n".join(buffer),
                    strategy="semantic",
                )
            )
            idx += 1
    return chunks
