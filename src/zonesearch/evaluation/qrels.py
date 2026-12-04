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


def load_qrels(path: str | Path) -> list[JudgedQuery]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    out = []
    for q in data["queries"]:
        out.append(
            JudgedQuery(
                id=q["id"],
                text=q["text"],
                judgments={k: int(v) for k, v in q["judgments"].items()},
                filters=Filters.create(**q.get("filters", {})),
            )
        )
    return out
