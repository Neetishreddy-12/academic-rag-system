"""Unit & integration tests for ingestion, cleaning, table extraction, and C1-C4 chunking."""

from __future__ import annotations

import os
from pathlib import Path
import pytest

os.environ["ACADEMIC_RAG_OFFLINE_EMBEDDINGS"] = "true"

from app.chunking.parent_child import run_chunker
from app.ingestion.cleaner import clean_page_text, detect_repeated_headers_footers
from app.ingestion.parser import ParsedPage
from app.ingestion.table_extractor import serialize_table


def test_cleaner_preserves_academic_numbers_and_removes_headers():
    pages = [
        "Lovely Professional University\nMinimum attendance is 75% for CSE-301.\nPage 1",
        "Lovely Professional University\nMedical condonation up to 10% applies.\nPage 2",
        "Lovely Professional University\nCredits required: 160.\nPage 3",
    ]
    repeated = detect_repeated_headers_footers(pages)
    assert "Lovely Professional University" in repeated
    cleaned = clean_page_text(pages[0], repeated_lines=repeated)
    assert "75%" in cleaned
    assert "CSE-301" in cleaned
    assert "Page 1" not in cleaned
    assert "Lovely Professional University" not in cleaned


def test_table_serialization_preserves_cell_relationships():
    text = serialize_table(
        ["Course", "Credits", "Category"],
        [["CSE-301 Operating Systems", "4", "Core"]],
        page_number=1,
    )
    assert "Course: CSE-301 Operating Systems" in text
    assert "Credits: 4" in text
    assert "Category: Core" in text


@pytest.mark.parametrize("strategy", ["fixed", "semantic", "section_aware", "parent_child"])
def test_chunking_strategies_and_metadata(strategy: str):
    pages = [
        ParsedPage(
            page_number=1,
            text=(
                "Section 2: Attendance Policy\n"
                + " ".join(["Minimum attendance requirement is 75% in each course."] * 35)
            ),
            section_hint="Section 2: Attendance Policy",
        )
    ]
    doc_meta = {
        "document_id": "doc_test_01",
        "title": "Academic Regulations",
        "category": "Attendance",
        "programme": "B.Tech CSE",
        "academic_year": "2026-27",
        "version": "1.0",
        "approval_status": "Approved",
    }
    chunks = run_chunker(strategy, pages, doc_meta, chunk_size=256, chunk_overlap=32)
    assert len(chunks) >= 1
    for ch in chunks:
        meta = ch.to_metadata()
        for key in (
            "chunk_id",
            "document_id",
            "document_title",
            "category",
            "programme",
            "academic_year",
            "version",
            "page_number",
            "section",
            "approval_status",
            "text",
        ):
            assert key in meta
        if strategy != "parent_child":
            assert ch.token_count <= 256
    if strategy == "parent_child":
        assert any(ch.parent_chunk_id is not None for ch in chunks)
