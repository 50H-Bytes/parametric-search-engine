"""Komut satırı arayüzü.

    zonesearch search "kablosuz kulaklık fiyat:<5000 stok:var" --scorer bm25f --explain
    zonesearch search "laptop -marka:lenovo" --weights 0.7,0.1,0.1,0.1 --scorer bm25
    zonesearch repl
    zonesearch stats
    zonesearch index --data data/processed/appliances.jsonl --out data/processed/appliances.idx.gz
    zonesearch search "ice maker" --index data/processed/appliances.idx.gz
    zonesearch evaluate --qrels data/sample/qrels.json --scorers boolean tfidf bm25 bm25f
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
from zonesearch.stemming import STEMMERS
from zonesearch.text import Analyzer

DEFAULT_DATA = os.environ.get("ZONESEARCH_DATA", "data/sample/products.json")


def _build_engine(args: argparse.Namespace) -> SearchEngine:
    options = {
        "weights": ZoneWeights.from_string(args.weights) if getattr(args, "weights", None) else None,
        "scorer": getattr(args, "scorer", "tfidf"),
    }
    if getattr(args, "index", None):
        if args.data or args.no_fold or args.prefix_len or args.stemmer:
            raise ValueError(
                "--index ile --data, --no-fold, --prefix-len ve --stemmer kullanılamaz; "
                "bu ayarlar indeks oluşturulurken belirlenir."
            )
        return SearchEngine.from_index(args.index, **options)
    analyzer = Analyzer(fold_ascii=not args.no_fold, prefix_len=args.prefix_len, stemmer=args.stemmer)
    return SearchEngine.from_file(args.data or DEFAULT_DATA, analyzer=analyzer, **options)


def _filters_from_args(args: argparse.Namespace) -> Filters:
    in_stock: bool | None = None
    if args.in_stock:
        in_stock = True
    elif args.out_of_stock:
        in_stock = False
    return Filters.create(
        min_price=args.min_price,
        max_price=args.max_price,
        min_rating=args.min_rating,
        categories=args.category,
        brands=args.brand,
        in_stock=in_stock,
        exclude_brands=args.exclude_brand,
        exclude_categories=args.exclude_category,
    )


def _print_results(results: list[SearchResult], explain: bool) -> None:
    if not results:
        print("Sonuç bulunamadı.")
        return
    print(f"{'#':>2}  {'skor':>6}  {'id':<6} {'fiyat':>9} {'puan':>4} {'stok':>5}  başlık [marka]")
    for i, r in enumerate(results, start=1):
        p = r.product
        price = f"{p.price:,.0f}" if p.price is not None else "-"
        rating = f"{p.rating:.1f}" if p.rating is not None else "-"
        stock = str(p.stock) if p.stock is not None else "-"
        print(
            f"{i:>2}  {r.score:6.3f}  {p.id:<6} {price:>9} {rating:>4} {stock:>5}  "
            f"{p.title} [{p.brand}]"
        )
        if explain:
            parts = "  ".join(f"{z.value}={r.zone_scores.get(z, 0):.3f}" for z in Zone)
            print(f"{'':>17}↳ {parts}")


def cmd_search(args: argparse.Namespace) -> int:
    engine = _build_engine(args)
    response = engine.search_with_stats(
        args.query, filters=_filters_from_args(args), top_k=args.top_k
    )
    if args.json:
        payload = [
            {
                "id": r.product.id,
                "title": r.product.title,
                "brand": r.product.brand,
                "price": r.product.price,
                "rating": r.product.rating,
                "stock": r.product.stock,
                "score": round(r.score, 6),
                "zone_scores": {z.value: round(s, 6) for z, s in r.zone_scores.items()},
            }
            for r in response.results
        ]
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        _print_results(response.results, args.explain)
        if args.show_time or args.explain:
            print(
                f"\n[{response.scorer_name}] {len(response.results)} sonuç "
                f"(aday: {response.total_candidates}, filtre sonrası: {response.filtered_count}) "
                f"· {response.latency_ms:.3f} ms"
            )
    return 0


def cmd_repl(args: argparse.Namespace) -> int:
    engine = _build_engine(args)
    print(
        f"{engine.index.num_docs} ürün yüklendi. Ağırlıklar: {engine.weights} | "
        f"skorlayıcı: {engine.scorer.name}. Çıkmak için boş satır / Ctrl+C."
    )
    try:
        while True:
            q = input("\nsorgu> ").strip()
            if not q:
                break
            try:
                resp = engine.search_with_stats(q, top_k=args.top_k)
                _print_results(resp.results, explain=True)
                print(f"⏱ {resp.latency_ms:.3f} ms")
            except ValueError as e:
                print(f"Hata: {e}")
    except (EOFError, KeyboardInterrupt):
        pass
    return 0


def cmd_index(args: argparse.Namespace) -> int:
    index = _build_engine(args).index
    index.save(args.out)
    print(f"{index.num_docs} ürün indekslendi: {args.out} ({Path(args.out).stat().st_size / 1e6:.1f} MB)")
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
    common.add_argument("--data", help=f"Ürün kataloğu, json/jsonl/csv (varsayılan: {DEFAULT_DATA})")
    common.add_argument("--no-fold", action="store_true", help="Türkçe karakter katlamayı kapat")
    common.add_argument("--prefix-len", type=int, default=None, help="İlk N karakter stemming")
    common.add_argument("--stemmer", choices=STEMMERS, help="Snowball gövdeleyici (ek paket ister)")

    stored = argparse.ArgumentParser(add_help=False)
    stored.add_argument("--index", help="Katalog yerine 'zonesearch index' ile kaydedilmiş indeksi kullan")

    ranking = argparse.ArgumentParser(add_help=False)
    ranking.add_argument("--weights", help="title,brand,description,review (ör. 0.4,0.3,0.2,0.1)")
    ranking.add_argument("--scorer", default="tfidf", choices=sorted(SCORERS))
    ranking.add_argument("-k", "--top-k", type=int, default=10)

    sub = p.add_subparsers(dest="command", required=True)

    s = sub.add_parser("search", parents=[common, stored, ranking], help="Tek sorgu çalıştır")
    s.add_argument("query")
    s.add_argument("--min-price", type=float)
    s.add_argument("--max-price", type=float)
    s.add_argument("--min-rating", type=float)
    s.add_argument("--category", action="append", help="Tekrarlanabilir")
    s.add_argument("--brand", action="append", help="Tekrarlanabilir")
    s.add_argument("--exclude-brand", action="append", help="Hariç tutulacak marka")
    s.add_argument("--exclude-category", action="append", help="Hariç tutulacak kategori")
    stock_group = s.add_mutually_exclusive_group()
    stock_group.add_argument("--in-stock", action="store_true", help="Yalnızca stoktaki ürünler")
    stock_group.add_argument("--out-of-stock", action="store_true", help="Yalnızca tükenen ürünler")
    s.add_argument("--explain", action="store_true", help="Bölge skorlarını göster")
    s.add_argument("--show-time", action="store_true", help="Sorgu gecikmesini (ms) göster")
    s.add_argument("--json", action="store_true", help="JSON çıktı")
    s.set_defaults(func=cmd_search)

    r = sub.add_parser("repl", parents=[common, stored, ranking], help="Etkileşimli arama")
    r.set_defaults(func=cmd_repl)

    ix = sub.add_parser("index", parents=[common], help="İndeksi oluşturup diske kaydet")
    ix.add_argument("--out", required=True, help="Çıktı dosyası (ör. data/processed/katalog.idx.gz)")
    ix.set_defaults(func=cmd_index)

    st = sub.add_parser("stats", parents=[common, stored], help="İndeks istatistikleri")
    st.set_defaults(func=cmd_stats)

    e = sub.add_parser("evaluate", parents=[common, stored], help="Ağırlık kombinasyonu deneyi")
    e.add_argument("--qrels", default="data/sample/qrels.json")
    e.add_argument("--weights-config", default="experiments/configs/weight_sets.json")
    e.add_argument("--grid-step", type=float, help="Verilirse config yerine simplex ızgarası")
    e.add_argument(
        "--scorers", nargs="+", default=["boolean", "tfidf", "bm25", "bm25f"], choices=sorted(SCORERS)
    )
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
