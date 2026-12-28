"""Alaka yargıları (qrels) dosya formatı::

    {
      "queries": [
        {
          "id": "q01",
          "text": "sony kulaklık",
          "filters": {"max_price": 5000},          # opsiyonel
          "judgments": {"p001": 2, "p003": 1}       # yazılmayan ürünler 0 kabul edilir
        }
      ]
    }
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

from zonesearch.filters import Filters


@dataclass(frozen=True)
class JudgedQuery:
    id: str
    text: str
    judgments: dict[str, int]
    filters: Filters = field(default_factory=Filters)
    query_type: str = ""


def load_qrels(path: str | Path) -> list[JudgedQuery]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    out = []
    for q in data["queries"]:
        out.append(
            JudgedQuery(
                id=q["id"],
                text=q["text"],
                judgments={k: int(v) for k, v in q.get("judgments", {}).items()},
                filters=Filters.create(**q.get("filters", {})),
                query_type=q.get("query_type", ""),
            )
        )
    return out


def save_qrels(
    queries: list[JudgedQuery],
    path: str | Path,
    *,
    note: str = "",
    annotator: str = "",
) -> Path:
    """Alaka yargılarını (qrels) standart JSON formatında diske kaydeder."""
    payload: dict[str, object] = {}
    if note:
        payload["_note"] = note
    if annotator:
        payload["annotator"] = annotator

    items = []
    for q in queries:
        entry: dict[str, object] = {"id": q.id, "text": q.text}
        if q.query_type:
            entry["query_type"] = q.query_type
        filters_dict = _serialize_filters(q.filters)
        if filters_dict:
            entry["filters"] = filters_dict
        entry["judgments"] = dict(sorted(q.judgments.items()))
        items.append(entry)

    payload["queries"] = items
    out_path = Path(path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return out_path


def _serialize_filters(f: Filters) -> dict[str, object]:
    out: dict[str, object] = {}
    if f.min_price is not None:
        out["min_price"] = f.min_price
    if f.max_price is not None:
        out["max_price"] = f.max_price
    if f.min_rating is not None:
        out["min_rating"] = f.min_rating
    if f.categories:
        out["categories"] = sorted(f.categories)
    if f.brands:
        out["brands"] = sorted(f.brands)
    if f.in_stock is not None:
        out["in_stock"] = f.in_stock
    if f.exclude_brands:
        out["exclude_brands"] = sorted(f.exclude_brands)
    if f.exclude_categories:
        out["exclude_categories"] = sorted(f.exclude_categories)
    return out
