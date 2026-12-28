"""Çoklu sistem varyantlarından alaka yargısı havuzu (pooling) oluşturma.

Her sorgu için belirtilen (ağırlık seti × skorlayıcı) kombinasyonlarının ilk `depth`
sonucunun birleşimi alınır ve yargıcının sistem sıralamasından etkilenmemesi (kör
değerlendirme) için deterministik bir tohumla karıştırılır.
"""

from __future__ import annotations

import json
import random
from collections.abc import Mapping, Sequence
from pathlib import Path

from zonesearch.engine import SearchEngine
from zonesearch.evaluation.qrels import JudgedQuery
from zonesearch.scoring import ZoneWeights

DEFAULT_POOL_SCORERS = ("boolean", "tfidf", "bm25", "bm25f")


def build_pool(
    engine: SearchEngine,
    queries: Sequence[JudgedQuery],
    weight_sets: Mapping[str, ZoneWeights],
    scorers: Sequence[str] = DEFAULT_POOL_SCORERS,
    *,
    depth: int = 10,
    seed: int = 42,
) -> dict[str, list[str]]:
    """Her sorgu kimliği için kör (karıştırılmış) aday ürün kimliği havuzu döndürür."""
    pool: dict[str, list[str]] = {}
    for q in queries:
        seen: set[str] = set()
        for scorer in scorers:
            for weights in weight_sets.values():
                results = engine.search(
                    q.text,
                    filters=q.filters,
                    weights=weights,
                    scorer=scorer,
                    top_k=depth,
                )
                for r in results:
                    seen.add(r.product.id)

        candidates = sorted(seen)
        rng = random.Random(f"{seed}:{q.id}")
        rng.shuffle(candidates)
        pool[q.id] = candidates
    return pool


def save_pool(pool: Mapping[str, Sequence[str]], path: str | Path) -> Path:
    """Havuzu tüm yargıcıların paylaşabilmesi için JSON olarak kaydeder."""
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    payload = {qid: list(pids) for qid, pids in pool.items()}
    out.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return out


def load_pool(path: str | Path) -> dict[str, list[str]]:
    """Daha önce kaydedilmiş havuzu diskten yükler."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return {str(qid): [str(pid) for pid in pids] for qid, pids in data.items()}
