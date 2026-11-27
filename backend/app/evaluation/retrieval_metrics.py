"""Information retrieval metrics: Precision@K, Recall@K, MRR, and nDCG@K."""

from __future__ import annotations

import math
from typing import Iterable, List, Sequence


def _dedup_preserve_order(items: Sequence[str], k: int) -> List[str]:
    seen: set[str] = set()
    out: List[str] = []
    for item in items:
        if item not in seen:
            seen.add(item)
            out.append(item)
            if len(out) >= k:
                break
    return out


def precision_at_k(retrieved_ids: Sequence[str], relevant_ids: Iterable[str], k: int = 5) -> float:
    rel = set(relevant_ids)
    top = list(retrieved_ids)[:k]
    if not top:
        return 0.0
    hits = sum(1 for item in top if item in rel)
    return hits / len(top)


def recall_at_k(retrieved_ids: Sequence[str], relevant_ids: Iterable[str], k: int = 5) -> float:
    rel = set(relevant_ids)
    if not rel:
        return 0.0
    top = _dedup_preserve_order(retrieved_ids, k)
    hits = sum(1 for item in top if item in rel)
    return hits / len(rel)


def mean_reciprocal_rank(retrieved_ids: Sequence[str], relevant_ids: Iterable[str]) -> float:
    rel = set(relevant_ids)
    for idx, item in enumerate(retrieved_ids, start=1):
        if item in rel:
            return 1.0 / idx
    return 0.0


def ndcg_at_k(retrieved_ids: Sequence[str], relevant_ids: Iterable[str], k: int = 5) -> float:
    rel = set(relevant_ids)
    top = _dedup_preserve_order(retrieved_ids, k)
    if not top or not rel:
        return 0.0
    dcg = sum((1.0 / math.log2(idx + 1)) for idx, item in enumerate(top, start=1) if item in rel)
    ideal_hits = min(len(rel), k)
    idcg = sum(1.0 / math.log2(idx + 1) for idx in range(1, ideal_hits + 1))
    return dcg / idcg if idcg > 0.0 else 0.0


def aggregate_retrieval_metrics(rows: List[dict]) -> dict:
    if not rows:
        return {"precision_at_5": 0.0, "recall_at_5": 0.0, "mrr": 0.0, "ndcg_at_5": 0.0}
    n = len(rows)
    return {
        "precision_at_5": round(sum(r["precision_at_5"] for r in rows) / n, 4),
        "recall_at_5": round(sum(r["recall_at_5"] for r in rows) / n, 4),
        "mrr": round(sum(r["mrr"] for r in rows) / n, 4),
        "ndcg_at_5": round(sum(r["ndcg_at_5"] for r in rows) / n, 4),
    }
