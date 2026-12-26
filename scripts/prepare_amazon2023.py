"""Amazon Reviews 2023 (McAuley Lab) kategorisini kanonik JSONL kataloğuna dönüştürür.

Ham dosyalar (Appliances: ~285 MB + ~929 MB) elle indirilir, repoya eklenmez::

    https://huggingface.co/datasets/McAuley-Lab/Amazon-Reviews-2023
        raw/meta_categories/meta_Appliances.jsonl   -> data/raw/amazon2023/
        raw/review_categories/Appliances.jsonl      -> data/raw/amazon2023/

Çalıştırma::

    python scripts/prepare_amazon2023.py --sample 10000

Dosyalar satır satır okunur; bellekte yalnızca seçilen ürünler ve yorumları tutulur.
Aynı girdi ve aynı --seed her zaman aynı çıktıyı üretir.
"""

from __future__ import annotations

import argparse
import heapq
import json
import random
import sys
from collections import Counter
from collections.abc import Iterator, Mapping
from pathlib import Path
from typing import Any

from zonesearch.cleaning import (
    Review,
    clean_text,
    comparison_key,
    normalize_category,
    select_reviews,
    unify_spellings,
)

# Aramaya katkısı olmayan ya da başka alanda zaten bulunan özellikler.
DROPPED_SPECS = frozenset(
    {
        "Brand", "Brand Name", "Manufacturer",  # brand bölgesinde
        "ASIN", "UPC", "Global Trade Identification Number",
        "Date First Available", "Best Sellers Rank", "Is Discontinued By Manufacturer",
        "Batteries Included?", "Batteries Required?", "Domestic Shipping", "International Shipping",
        "Item Package Quantity", "Package Dimensions",
    }
)


def read_jsonl(path: Path) -> Iterator[dict[str, Any]]:
    with path.open(encoding="utf-8") as f:
        for line in f:
            if line.strip():
                yield json.loads(line)


def extract_brand(meta: Mapping[str, Any]) -> str:
    details = meta.get("details") or {}
    candidates = (
        details.get("Brand"), details.get("Brand Name"), meta.get("store"), details.get("Manufacturer")
    )
    return next((b for c in candidates if isinstance(c, str) and (b := clean_text(c))), "")


def rejection_reason(meta: Mapping[str, Any], min_ratings: int) -> str | None:
    """Ürün kataloğa alınmayacaksa nedenini, alınacaksa None döndürür."""
    if not clean_text(meta.get("title")):
        return "başlık yok"
    price = meta.get("price")
    if not isinstance(price, (int, float)) or price <= 0:
        return "geçerli fiyat yok"
    if (meta.get("rating_number") or 0) < min_ratings:
        return f"{min_ratings}'ten az puan"
    if not extract_brand(meta):
        return "marka yok"
    if not normalize_category(meta.get("categories")):
        return "kategori yok"
    return None


def is_part(category: str) -> bool:
    return "Parts & Accessories" in category


def select_ids(
    meta_path: Path, sample: int, min_ratings: int, max_parts_share: float, seed: int
) -> tuple[set[str], Counter]:
    """Uygun ürünlerden rastgele örneklem seçer.

    * Marka + başlığı aynı olan ilanlardan yalnızca en çok puan alanı tutulur.
    * Yedek parça/aksesuar oranı `max_parts_share` ile sınırlanır; ham veride uygun ürünlerin
      yaklaşık %90'ı parçadır ve sınırlanmazsa tam cihazlar sonuçlarda kaybolur.
    """
    report: Counter = Counter()
    best: dict[tuple[str, str], tuple[int, str, bool]] = {}
    for meta in read_jsonl(meta_path):
        report["okunan ürün"] += 1
        if reason := rejection_reason(meta, min_ratings):
            report[f"elenen: {reason}"] += 1
            continue
        key = (comparison_key(extract_brand(meta)), comparison_key(clean_text(meta["title"])))
        entry = (meta["rating_number"], meta["parent_asin"], is_part(normalize_category(meta["categories"])))
        if key in best:
            report["elenen: yinelenen ilan"] += 1
            best[key] = max(best[key], entry)
        else:
            best[key] = entry
    parts = sorted(asin for _, asin, part in best.values() if part)
    appliances = sorted(asin for _, asin, part in best.values() if not part)
    report["uygun cihaz"], report["uygun parça"] = len(appliances), len(parts)

    rng = random.Random(seed)
    if max_parts_share >= 1:
        pool = sorted(parts + appliances)
        return set(rng.sample(pool, min(sample, len(pool)))), report
    parts_per_appliance = max_parts_share / (1 - max_parts_share)
    n_parts = min(len(parts), int(sample * max_parts_share), int(len(appliances) * parts_per_appliance))
    n_appliances = min(len(appliances), sample - n_parts)
    return set(rng.sample(appliances, n_appliances) + rng.sample(parts, n_parts)), report


def build_record(meta: Mapping[str, Any], max_description: int) -> dict[str, Any]:
    parts = [*(meta.get("features") or []), *(meta.get("description") or [])]
    specs = {
        clean_text(k): clean_text(v)
        for k, v in (meta.get("details") or {}).items()
        if isinstance(v, str) and k not in DROPPED_SPECS and clean_text(v)
    }
    return {
        "id": meta["parent_asin"],
        "title": clean_text(meta["title"]),
        "brand": extract_brand(meta),
        "category": normalize_category(meta["categories"]),
        "price": meta["price"],
        "rating": meta.get("average_rating"),
        "rating_count": meta["rating_number"],
        "description": clean_text(" ".join(parts), max_description),
        "specs": specs,
        "reviews": [],
    }


def collect_reviews(path: Path, ids: set[str], keep: int) -> dict[str, list[Review]]:
    """Her ürün için en önemli `keep` yorumu sabit boyutlu yığında (heap) biriktirir."""
    heaps: dict[str, list[Review]] = {i: [] for i in ids}
    for r in read_jsonl(path):
        heap = heaps.get(r["parent_asin"])
        if heap is None:
            continue
        title = (r.get("title") or "").strip()
        separator = " " if not title or title[-1] in ".!?…" else ". "
        text = title + separator + (r.get("text") or "").strip()
        review = Review(
            r.get("helpful_vote") or 0, bool(r.get("verified_purchase")), r.get("timestamp") or 0, text
        )
        if len(heap) < keep:
            heapq.heappush(heap, review)
        else:
            heapq.heappushpop(heap, review)
    return heaps


def prepare(
    meta_path: Path,
    reviews_path: Path,
    output: Path,
    sample: int = 10_000,
    min_ratings: int = 5,
    max_reviews: int = 20,
    max_review_chars: int = 500,
    max_description: int = 3000,
    max_parts_share: float = 0.5,
    seed: int = 42,
) -> Counter:
    ids, report = select_ids(meta_path, sample, min_ratings, max_parts_share, seed)
    records = {
        m["parent_asin"]: build_record(m, max_description)
        for m in read_jsonl(meta_path)
        if m["parent_asin"] in ids
    }
    brands = unify_spellings(r["brand"] for r in records.values())
    # Kısa/yinelenen yorumlar sonradan eleneceği için iki kat aday toplanır.
    reviews = collect_reviews(reviews_path, ids, keep=2 * max_reviews)

    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", encoding="utf-8", newline="\n") as f:
        for product_id in sorted(records):
            record = records[product_id]
            record["brand"] = brands[record["brand"]]
            report["seçilen parça" if is_part(record["category"]) else "seçilen cihaz"] += 1
            record["reviews"] = select_reviews(reviews[product_id], max_reviews, max_review_chars)
            report["yazılan yorum"] += len(record["reviews"])
            report["yorumsuz ürün"] += not record["reviews"]
            f.write(json.dumps(record, ensure_ascii=False) + "\n")
    return report


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    raw = Path("data/raw/amazon2023")
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--meta", type=Path, default=raw / "meta_Appliances.jsonl")
    p.add_argument("--reviews", type=Path, default=raw / "Appliances.jsonl")
    p.add_argument("--output", type=Path, default=Path("data/processed/appliances.jsonl"))
    p.add_argument("--sample", type=int, default=10_000, help="Katalogdaki en fazla ürün sayısı")
    p.add_argument("--min-ratings", type=int, default=5, help="Ürünün en az puan sayısı")
    p.add_argument("--max-reviews", type=int, default=20, help="Ürün başına en fazla yorum")
    p.add_argument("--max-review-chars", type=int, default=500)
    p.add_argument("--max-description", type=int, default=3000, help="Açıklamanın en fazla karakteri")
    p.add_argument("--max-parts-share", type=float, default=0.5, help="Yedek parçaların en fazla oranı (0-1)")
    p.add_argument("--seed", type=int, default=42)
    args = p.parse_args(argv)

    if args.sample < 1 or not 0 <= args.max_parts_share <= 1:
        p.error("--sample en az 1, --max-parts-share 0 ile 1 arasında olmalı")
    for path in (args.meta, args.reviews):
        if not path.is_file():
            p.error(f"Dosya bulunamadı: {path}\nİndirme adresleri için: --help")

    report = prepare(
        args.meta, args.reviews, args.output, args.sample, args.min_ratings,
        args.max_reviews, args.max_review_chars, args.max_description,
        args.max_parts_share, args.seed,
    )
    for name, count in report.items():
        print(f"{name:<28}{count:>10,}")
    print(f"Çıktı: {args.output} ({args.output.stat().st_size / 1e6:.1f} MB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
