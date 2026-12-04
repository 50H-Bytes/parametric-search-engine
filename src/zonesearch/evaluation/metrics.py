"""Sıralı sonuç listesi için standart IR metrikleri.

`ranked`    : sistemin döndürdüğü ürün id listesi (sıralı)
`judgments` : {ürün_id: derece}  (0 = alakasız, 1 = kısmen alakalı, 2 = çok alakalı)
İkili metriklerde (P, R, AP, RR) derece >= `threshold` olanlar alakalı sayılır.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence


def _relevant(judgments: Mapping[str, int], threshold: int) -> set[str]:
    return {d for d, g in judgments.items() if g >= threshold}


def precision_at_k(
    ranked: Sequence[str], judgments: Mapping[str, int], k: int, threshold: int = 1
) -> float:
    rel = _relevant(judgments, threshold)
    return sum(1 for d in ranked[:k] if d in rel) / k


def recall_at_k(
    ranked: Sequence[str], judgments: Mapping[str, int], k: int, threshold: int = 1
) -> float:
    rel = _relevant(judgments, threshold)
    if not rel:
        return 0.0
    return sum(1 for d in ranked[:k] if d in rel) / len(rel)


def average_precision(
    ranked: Sequence[str], judgments: Mapping[str, int], threshold: int = 1
) -> float:
    rel = _relevant(judgments, threshold)
    if not rel:
        return 0.0
    hits, total = 0, 0.0
    for i, d in enumerate(ranked, start=1):
        if d in rel:
            hits += 1
            total += hits / i
    return total / len(rel)


def reciprocal_rank(
    ranked: Sequence[str], judgments: Mapping[str, int], threshold: int = 1
) -> float:
    rel = _relevant(judgments, threshold)
    for i, d in enumerate(ranked, start=1):
        if d in rel:
            return 1.0 / i
    return 0.0


def dcg_at_k(gains: Sequence[int], k: int) -> float:
    return sum((2**g - 1) / math.log2(i + 1) for i, g in enumerate(gains[:k], start=1))


def ndcg_at_k(ranked: Sequence[str], judgments: Mapping[str, int], k: int) -> float:
    gains = [judgments.get(d, 0) for d in ranked]
    ideal = sorted(judgments.values(), reverse=True)
    idcg = dcg_at_k(ideal, k)
    return dcg_at_k(gains, k) / idcg if idcg else 0.0
