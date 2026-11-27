"""Benchmark dataset loader and synthetic sample corpus generator."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List

from app.config import settings


def load_benchmark_questions(max_questions: int | None = None) -> List[Dict[str, Any]]:
    path: Path = settings.evaluation_dir / "questions.json"
    if not path.exists():
        return []
    data = json.loads(path.read_text(encoding="utf-8"))
    return data[:max_questions] if max_questions else data
