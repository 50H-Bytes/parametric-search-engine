"""İndeksleme, diske yazma/yükleme ve sorgu sürelerini farklı katalog boyutlarında ölçer.

    python scripts/benchmark.py --data data/processed/appliances.jsonl

Her süre, tekrarlar arasındaki medyandır.
Kayıtlı indeksin sonuçlarının taze indeksle aynı olduğu da denetlenir.
"""

from __future__ import annotations

import argparse
import random
import sys
import tempfile
import time
from collections.abc import Callable
from pathlib import Path
from statistics import median, quantiles
from typing import Any

from zonesearch import SearchEngine, ZoneIndex, load_products
from zonesearch.scoring import SCORERS

QUERIES = (
    "ice maker", "countertop ice maker price:<150", "samsung refrigerator", "water filter",
    "quiet portable washer rating:>=4", "dryer belt replacement", "range hood stainless steel",
    "whirlpool dishwasher -brand:ge", "easy to install", "category:Refrigerators price:200-800",
)


def timed(fn: Callable[[], Any], repeats: int) -> tuple[float, Any]:
    """(medyan süre [sn], son sonuç)"""
    times, result = [], None
    for _ in range(repeats):
        result = None  # önceki kopya, sonraki ölçümden önce bellekten çıksın
        start = time.perf_counter()
        result = fn()
        times.append(time.perf_counter() - start)
    return median(times), result


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--data", required=True)
    p.add_argument("--sizes", type=int, nargs="+", default=[1000, 3000], help="Tam kataloğa ek boyutlar")
    p.add_argument("--repeats", type=int, default=2)
    p.add_argument("--query-repeats", type=int, default=5)
    args = p.parse_args(argv)

    products = load_products(args.data)
    random.Random(42).shuffle(products)
    sizes = sorted({s for s in args.sizes if s < len(products)} | {len(products)})

    print("| Ürün | İndeksleme (sn) | Kaydetme (sn) | Yükleme (sn) | Dosya (MB) |")
    print("|---:|---:|---:|---:|---:|")
    with tempfile.TemporaryDirectory() as tmp:
        for size in sizes:
            path = Path(tmp) / f"{size}.idx.gz"
            build, index = timed(lambda n=size: ZoneIndex().add_all(products[:n]), args.repeats)
            save, _ = timed(lambda i=index, f=path: i.save(f), args.repeats)
            load, loaded = timed(lambda f=path: ZoneIndex.load(f), args.repeats)
            print(f"| {size} | {build:.2f} | {save:.2f} | {load:.2f} | {path.stat().st_size / 1e6:.1f} |")

    print(f"\n{sizes[-1]} üründe sorgu süresi ({len(QUERIES)} sorgu × {args.query_repeats} tekrar):\n")
    print("| Skorlayıcı | Medyan (ms) | p95 (ms) |")
    print("|---|---:|---:|")
    fresh, restored = SearchEngine(index), SearchEngine(loaded)
    for scorer in SCORERS:
        times = []
        for q in QUERIES:
            if fresh.search(q, scorer=scorer, top_k=None) != restored.search(q, scorer=scorer, top_k=None):
                raise SystemExit(f"HATA: kayıtlı indeks farklı sonuç verdi: {scorer} / {q}")
            for _ in range(args.query_repeats):
                start = time.perf_counter()
                restored.search(q, scorer=scorer)
                times.append((time.perf_counter() - start) * 1000)
        print(f"| {scorer} | {median(times):.1f} | {quantiles(times, n=20)[-1]:.1f} |")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
