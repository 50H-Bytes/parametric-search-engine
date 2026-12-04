"""Komut satırı arayüzü.

    zonesearch search "kablosuz kulaklık fiyat:<5000" --explain
    zonesearch search "laptop" --weights 0.7,0.1,0.1,0.1 --scorer boolean
    zonesearch repl
    zonesearch stats
    zonesearch evaluate --qrels data/sample/qrels.json --weights-config experiments/configs/weight_sets.json
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from zonesearch.engine import SearchEngine
from zonesearch.evaluation.experiment import evaluate, load_weight_sets, simplex_grid, write_reports
from zonesearch.evaluation.qrels import load_qrels
from zonesearch.filters import Filters
from zonesearch.models import SearchResult, Zone
from zonesearch.scoring import SCORERS, ZoneWeights
from zonesearch.text import Analyzer

DEFAULT_DATA = os.environ.get("ZONESEARCH_DATA", "data/sample/products.json")


def _build_engine(args: argparse.Namespace) -> SearchEngine:
    analyzer = Analyzer(fold_ascii=not args.no_fold, prefix_len=args.prefix_len)
    weights = ZoneWeights.from_string(args.weights) if getattr(args, "weights", None) else None
    return SearchEngine.from_file(
        args.data, analyzer=analyzer, weights=weights, scorer=getattr(args, "scorer", "tfidf")
    )


def _filters_from_args(args: argparse.Namespace) -> Filters:
    return Filters.create(
        min_price=args.min_price,
        max_price=args.max_price,
        min_rating=args.min_rating,
        categories=args.category,
        brands=args.brand,
    )


def _print_results(results: list[SearchResult], explain: bool) -> None:
    if not results:
        print("Sonuç bulunamadı.")
        return
    print(f"{'#':>2}  {'skor':>6}  {'id':<6} {'fiyat':>9} {'puan':>4}  başlık [marka]")
    for i, r in enumerate(results, start=1):
        p = r.product
        price = f"{p.price:,.0f}" if p.price is not None else "-"
        rating = f"{p.rating:.1f}" if p.rating is not None else "-"
        print(f"{i:>2}  {r.score:6.3f}  {p.id:<6} {price:>9} {rating:>4}  {p.title} [{p.brand}]")
        if explain:
            parts = "  ".join(f"{z.value}={r.zone_scores.get(z, 0):.2f}" for z in Zone)
            print(f"{'':>17}↳ {parts}")


def cmd_search(args: argparse.Namespace) -> int:
    engine = _build_engine(args)
    results = engine.search(args.query, filters=_filters_from_args(args), top_k=args.top_k)
    if args.json:
        payload = [
            {
                "id": r.product.id,
                "title": r.product.title,
                "brand": r.product.brand,
                "price": r.product.price,
                "rating": r.product.rating,
                "score": round(r.score, 6),
                "zone_scores": {z.value: round(s, 6) for z, s in r.zone_scores.items()},
            }
            for r in results
        ]
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        _print_results(results, args.explain)
    return 0


def cmd_repl(args: argparse.Namespace) -> int:
    engine = _build_engine(args)
    print(f"{engine.index.num_docs} ürün yüklendi. Ağırlıklar: {engine.weights} | "
          f"skorlayıcı: {engine.scorer.name}. Çıkmak için boş satır / Ctrl+C.")
    try:
        while True:
            q = input("\nsorgu> ").strip()
            if not q:
                break
            try:
                _print_results(engine.search(q, top_k=args.top_k), explain=True)
            except ValueError as e:
                print(f"Hata: {e}")
    except (EOFError, KeyboardInterrupt):
        pass
    return 0


def cmd_stats(args: argparse.Namespace) -> int:
    engine = _build_engine(args)
    print(json.dumps(engine.index.stats(), ensure_ascii=False, indent=2))
    return 0


def cmd_evaluate(args: argparse.Namespace) -> int:
    engine = _build_engine(args)
    queries = load_qrels(args.qrels)
    if args.grid_step:
        weight_sets = dict(simplex_grid(args.grid_step))
    else:
        weight_sets = load_weight_sets(args.weights_config)
    runs = [
        evaluate(engine, queries, w, scorer, name=name)
        for scorer in args.scorers
        for name, w in weight_sets.items()
    ]
    md = write_reports(runs, args.out_dir)
    print(md.read_text(encoding="utf-8"))
    print(f"Sonuçlar: {Path(args.out_dir).resolve()}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="zonesearch", description="Çok alanlı ürün arama motoru")
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--data", default=DEFAULT_DATA, help="Ürün kataloğu (json/jsonl/csv)")
    common.add_argument("--no-fold", action="store_true", help="Türkçe karakter katlamayı kapat")
    common.add_argument("--prefix-len", type=int, default=None, help="İlk N karakter stemming")

    ranking = argparse.ArgumentParser(add_help=False)
    ranking.add_argument("--weights", help="title,brand,description,review (ör. 0.4,0.3,0.2,0.1)")
    ranking.add_argument("--scorer", default="tfidf", choices=sorted(SCORERS))
    ranking.add_argument("-k", "--top-k", type=int, default=10)

    sub = p.add_subparsers(dest="command", required=True)

    s = sub.add_parser("search", parents=[common, ranking], help="Tek sorgu çalıştır")
    s.add_argument("query")
    s.add_argument("--min-price", type=float)
    s.add_argument("--max-price", type=float)
    s.add_argument("--min-rating", type=float)
    s.add_argument("--category", action="append", help="Tekrarlanabilir")
    s.add_argument("--brand", action="append", help="Tekrarlanabilir")
    s.add_argument("--explain", action="store_true", help="Bölge skorlarını göster")
    s.add_argument("--json", action="store_true", help="JSON çıktı")
    s.set_defaults(func=cmd_search)

    r = sub.add_parser("repl", parents=[common, ranking], help="Etkileşimli arama")
    r.set_defaults(func=cmd_repl)

    st = sub.add_parser("stats", parents=[common], help="İndeks istatistikleri")
    st.set_defaults(func=cmd_stats)

    e = sub.add_parser("evaluate", parents=[common], help="Ağırlık kombinasyonu deneyi")
    e.add_argument("--qrels", default="data/sample/qrels.json")
    e.add_argument("--weights-config", default="experiments/configs/weight_sets.json")
    e.add_argument("--grid-step", type=float, help="Verilirse config yerine simplex ızgarası")
    e.add_argument("--scorers", nargs="+", default=["boolean", "tfidf"], choices=sorted(SCORERS))
    e.add_argument("--out-dir", default="experiments/results")
    e.set_defaults(func=cmd_evaluate)
    return p


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except (ValueError, FileNotFoundError) as e:
        print(f"Hata: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
