"""Bölge ağırlığı kombinasyonlarını karşılaştıran deney koşucusu.

Her (ağırlık seti × skorlayıcı) için tüm qrels sorgularını çalıştırır ve ortalama
P@5, nDCG@10, MRR, MAP, tahmini CTR@10 ve beklenen tıklama sayısını raporlar.
"""

from __future__ import annotations

import csv
import itertools
import json
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path
from statistics import mean

from zonesearch.engine import SearchEngine
from zonesearch.evaluation.click_model import PositionBasedModel
from zonesearch.evaluation.metrics import (
    average_precision,
    ndcg_at_k,
    precision_at_k,
    reciprocal_rank,
)
from zonesearch.evaluation.qrels import JudgedQuery
from zonesearch.scoring import ZoneWeights

METRICS = ("P@5", "nDCG@10", "MRR", "MAP", "ExpCTR@10", "ExpClicks@10")


@dataclass(frozen=True)
class RunResult:
    name: str
    scorer: str
    weights: ZoneWeights
    metrics: dict[str, float]
    per_query: dict[str, dict[str, float]]


def evaluate(
    engine: SearchEngine,
    queries: Sequence[JudgedQuery],
    weights: ZoneWeights,
    scorer: str,
    click_model: PositionBasedModel | None = None,
    name: str = "",
) -> RunResult:
    cm = click_model or PositionBasedModel()
    per_query: dict[str, dict[str, float]] = {}
    for q in queries:
        results = engine.search(q.text, filters=q.filters, weights=weights, scorer=scorer, top_k=None)
        ranked = [r.product.id for r in results]
        per_query[q.id] = {
            "P@5": precision_at_k(ranked, q.judgments, 5),
            "nDCG@10": ndcg_at_k(ranked, q.judgments, 10),
            "MRR": reciprocal_rank(ranked, q.judgments),
            "MAP": average_precision(ranked, q.judgments),
            "ExpCTR@10": cm.expected_ctr(ranked, q.judgments, 10),
            "ExpClicks@10": cm.expected_clicks(ranked, q.judgments, 10),
        }
    metrics = {m: mean(v[m] for v in per_query.values()) for m in METRICS}
    return RunResult(name or str(weights), scorer, weights, metrics, per_query)


def load_weight_sets(path: str | Path) -> dict[str, ZoneWeights]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return {name: ZoneWeights.from_dict(w) for name, w in data.items()}


def simplex_grid(step: float = 0.1) -> Iterable[tuple[str, ZoneWeights]]:
    """Toplamı 1 olan tüm (title, brand, description, review) kombinasyonları."""
    n = round(1 / step)
    for a, b, c in itertools.product(range(n + 1), repeat=3):
        d = n - a - b - c
        if d < 0:
            continue
        w = ZoneWeights(a / n, b / n, c / n, d / n)
        if sum(w.as_dict().values()) > 0:
            yield f"grid({w})", w


def write_reports(results: Sequence[RunResult], out_dir: str | Path, sort_by: str = "nDCG@10") -> Path:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    ranked = sorted(results, key=lambda r: -r.metrics[sort_by])

    with (out / "summary.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["name", "scorer", "title", "brand", "description", "review", *METRICS])
        for r in ranked:
            w.writerow([
                r.name, r.scorer, *r.weights.as_dict().values(),
                *(f"{r.metrics[m]:.4f}" for m in METRICS),
            ])

    lines = [
        f"| Ad | Skorlayıcı | Ağırlıklar (T,B,D,R) | {' | '.join(METRICS)} |",
        "|" + "---|" * (3 + len(METRICS)),
    ]
    for r in ranked:
        cells = " | ".join(f"{r.metrics[m]:.3f}" for m in METRICS)
        lines.append(f"| {r.name} | {r.scorer} | {r.weights} | {cells} |")
    md = out / "summary.md"
    md.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return md
