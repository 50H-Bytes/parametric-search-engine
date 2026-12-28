"""Uçtan uca deney koşucusu (Görev 3.5 & 3.6).

docs/EXPERIMENT_PLAN.md içindeki tüm deney ve analiz adımlarını tek komutta çalıştırır:
  1. Ağırlık setleri × skorlayıcılar
  2. Simplex ızgara araması + k-katlı çapraz doğrulama (aşırı uyum kontrolü)
  3. İstatistiksel anlamlılık (Wilcoxon signed-rank + paired t-test)
  4. Sorgu tipine göre kırılım
  5. CTR duyarlılık analizi (Kendall's τ)
  6. Prefix-stemming ablasyonu (None, 4, 5, 6)
  7. İsteğe bağlı: rapor grafiklerinin üretimi (experiments/plots.py)

Kullanım:
    python experiments/run_full_experiment.py --data data/sample/products.json --qrels data/sample/qrels.json
"""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

from zonesearch import SearchEngine, ZoneWeights
from zonesearch.evaluation import (
    breakdown_by_query_type,
    ctr_sensitivity_analysis,
    kfold_grid_search,
    load_qrels,
    paired_t_test,
    wilcoxon_signed_rank,
)
from zonesearch.evaluation.experiment import METRICS, evaluate, load_weight_sets, simplex_grid, write_reports
from zonesearch.text import Analyzer


def run_full_experiment(
    *,
    data_path: str | Path,
    qrels_path: str | Path,
    weights_path: str | Path,
    out_dir: str | Path,
    scorers: tuple[str, ...] = ("boolean", "tfidf", "bm25", "bm25f"),
    grid_scorer: str = "tfidf",
    grid_step: float = 0.1,
    k_folds: int = 5,
    figures_dir: str | Path | None = None,
) -> Path:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)

    engine = SearchEngine.from_file(data_path)
    queries = load_qrels(qrels_path)
    weight_sets = load_weight_sets(weights_path)
    qids = [q.id for q in queries]

    # 1. Ağırlık setleri × skorlayıcılar
    ws_results = [
        evaluate(engine, queries, w, scorer=s, name=name)
        for s in scorers
        for name, w in weight_sets.items()
    ]
    write_reports(ws_results, out / "weight_sets")

    # 2. Simplex ızgarası
    grid_results = [
        evaluate(engine, queries, w, scorer=grid_scorer, name=name)
        for name, w in simplex_grid(grid_step)
    ]
    write_reports(grid_results, out / "grid")

    # 3. k-katlı çapraz doğrulamalı ızgara araması (aşırı uyum kontrolü)
    actual_folds = min(k_folds, len(queries))
    kf = kfold_grid_search(
        engine,
        queries,
        scorer=grid_scorer,
        step=grid_step,
        k_folds=actual_folds,
        seed=42,
        metric="nDCG@10",
    )
    oof_vec = [kf.out_of_fold_per_query[qid] for qid in qids]
    base_vec = [kf.baseline_per_query[qid] for qid in qids]
    oof_wilcoxon = wilcoxon_signed_rank(oof_vec, base_vec)
    oof_ttest = paired_t_test(oof_vec, base_vec)

    # Varsayılan vs uniform (H1) ve varsayılan vs review_heavy (H2) testleri
    by_name_grid = {r.name: r for r in ws_results if r.scorer == grid_scorer}
    default_key = next((k for k in by_name_grid if k.startswith("default")), None)
    stat_comparisons: dict[str, dict[str, float | bool | int]] = {}
    if default_key:
        def_vec = [by_name_grid[default_key].per_query[qid]["nDCG@10"] for qid in qids]
        for other_key in ("uniform", "review_heavy", "title_heavy", "brand_heavy", "content_heavy"):
            if other_key in by_name_grid:
                other_vec = [by_name_grid[other_key].per_query[qid]["nDCG@10"] for qid in qids]
                w_res = wilcoxon_signed_rank(def_vec, other_vec)
                t_res = paired_t_test(def_vec, other_vec)
                stat_comparisons[f"default_vs_{other_key}"] = {
                    "mean_diff_ndcg10": round(w_res.mean_diff, 4),
                    "wilcoxon_W": round(w_res.statistic, 4),
                    "wilcoxon_p": round(w_res.p_value, 4),
                    "wilcoxon_sig_05": w_res.significant_05,
                    "t_stat": round(t_res.t_statistic, 4),
                    "t_p": round(t_res.p_value, 4),
                    "n_nonzero": w_res.n_nonzero,
                }

    kfold_payload = {
        "scorer": kf.scorer,
        "metric": kf.metric,
        "k_folds": kf.k_folds,
        "mean_oof_test_score": round(kf.mean_test_score, 4),
        "mean_baseline_score": round(kf.mean_baseline_score, 4),
        "oof_vs_baseline_wilcoxon_p": round(oof_wilcoxon.p_value, 4),
        "oof_vs_baseline_t_p": round(oof_ttest.p_value, 4),
        "folds": [
            {
                "fold": f.fold,
                "best_weights": f.best_weights.as_dict(),
                "train_score": round(f.train_score, 4),
                "test_score": round(f.test_score, 4),
                "baseline_test_score": round(f.baseline_test_score, 4),
            }
            for f in kf.folds
        ],
        "pairwise_tests": stat_comparisons,
    }
    (out / "statistical_summary.json").write_text(
        json.dumps(kfold_payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )

    # 4. Sorgu tipine göre kırılım
    with (out / "query_type_breakdown.csv").open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["weight_set", "scorer", "query_type", *METRICS])
        for r in ws_results:
            if r.scorer != grid_scorer:
                continue
            br = breakdown_by_query_type(r, queries)
            for qtype, mvals in br.items():
                writer.writerow([r.name, r.scorer, qtype, *(f"{mvals[m]:.4f}" for m in METRICS)])

    # 5. CTR duyarlılık analizi
    ctr_rows = ctr_sensitivity_analysis(engine, queries, weight_sets, scorer=grid_scorer)
    with (out / "ctr_sensitivity.csv").open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["eta", "alpha_name", "kendall_tau", "top_weight_set"])
        for row in ctr_rows:
            writer.writerow([
                row.eta,
                row.alpha_name,
                f"{row.kendall_tau_vs_baseline:.4f}",
                row.ranking[0] if row.ranking else "",
            ])

    # 6. Prefix-stemming ablasyonu
    ablation_rows: list[tuple[str, dict[str, float]]] = []
    for prefix_len in (None, 4, 5, 6):
        eng_stem = SearchEngine.from_file(data_path, analyzer=Analyzer(prefix_len=prefix_len))
        res_stem = evaluate(eng_stem, queries, ZoneWeights(), scorer=grid_scorer, name=f"prefix={prefix_len}")
        ablation_rows.append((str(prefix_len), res_stem.metrics))

    with (out / "stemming_ablation.csv").open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["prefix_len", *METRICS])
        for label, mvals in ablation_rows:
            writer.writerow([label, *(f"{mvals[m]:.4f}" for m in METRICS)])

    # 7. Rapora hazır özet Markdown
    summary_md = _build_markdown_summary(
        grid_scorer=grid_scorer,
        kfold_payload=kfold_payload,
        ctr_rows=ctr_rows,
        ablation_rows=ablation_rows,
    )
    summary_path = out / "report_summary.md"
    summary_path.write_text(summary_md, encoding="utf-8")

    # 8. İsteğe bağlı grafik üretimi
    if figures_dir is not None:
        try:
            from experiments.plots import generate_all_plots
        except ImportError:
            from plots import generate_all_plots  # type: ignore[import-not-found]

        generate_all_plots(out, figures_dir)

    return summary_path


def _build_markdown_summary(
    *,
    grid_scorer: str,
    kfold_payload: dict[str, object],
    ctr_rows: list[object],
    ablation_rows: list[tuple[str, dict[str, float]]],
) -> str:
    lines = [
        f"# Deney Özeti (`{grid_scorer}`)",
        "",
        "## k-Katlı Çapraz Doğrulamalı Izgara Araması",
        f"- **k-fold test ortalama nDCG@10:** `{kfold_payload['mean_oof_test_score']:.4f}`",
        f"- **Varsayılan (0.4/0.3/0.2/0.1) nDCG@10:** `{kfold_payload['mean_baseline_score']:.4f}`",
        f"- **Wilcoxon p-değeri:** `{kfold_payload['oof_vs_baseline_wilcoxon_p']:.4f}`",
        f"- **Paired t-test p-değeri:** `{kfold_payload['oof_vs_baseline_t_p']:.4f}`",
        "",
        "## İkili İstatistiksel Karşılaştırmalar (nDCG@10)",
        "| Karşılaştırma | Ortalama Fark | Wilcoxon p | Paired t p | Anlamlı (α=0.05) |",
        "|---|---:|---:|---:|:---:|",
    ]
    pairwise = kfold_payload.get("pairwise_tests", {})
    if isinstance(pairwise, dict):
        for label, vals in pairwise.items():
            sig = "Evet" if vals["wilcoxon_sig_05"] else "Hayır"
            lines.append(
                f"| `{label}` | {vals['mean_diff_ndcg10']:+.4f} | "
                f"{vals['wilcoxon_p']:.4f} | {vals['t_p']:.4f} | {sig} |"
            )

    lines.extend([
        "",
        "## CTR Duyarlılık Analizi (Kendall's τ)",
        "| η | α senaryosu | Kendall's τ | En iyi ağırlık seti |",
        "|---:|---|---:|---|",
    ])
    for row in ctr_rows:
        top_w = row.ranking[0] if row.ranking else "—"
        lines.append(
            f"| {row.eta:g} | {row.alpha_name} | {row.kendall_tau_vs_baseline:.4f} | {top_w} |"
        )

    lines.extend([
        "",
        "## Prefix-Stemming Ablasyonu",
        f"| prefix_len | {' | '.join(METRICS)} |",
        "|---|" + "---:|" * len(METRICS),
    ])
    for label, mvals in ablation_rows:
        cells = " | ".join(f"{mvals[m]:.3f}" for m in METRICS)
        lines.append(f"| {label} | {cells} |")

    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description="Tüm değerlendirme deneylerini uçtan uca çalıştırır.")
    parser.add_argument("--data", default="data/sample/products.json", help="Katalog yolu")
    parser.add_argument("--qrels", default="data/sample/qrels.json", help="qrels JSON yolu")
    parser.add_argument("--weights", default="experiments/configs/weight_sets.json", help="Ağırlık setleri")
    parser.add_argument(
        "--scorers", nargs="+", default=["boolean", "tfidf", "bm25", "bm25f"], help="Skorlayıcılar"
    )
    parser.add_argument("--grid-scorer", default="tfidf", help="Izgara ve istatistikler için skorlayıcı")
    parser.add_argument("--grid-step", type=float, default=0.1, help="Simplex ızgara adımı")
    parser.add_argument("--k-folds", type=int, default=5, help="Çapraz doğrulama katlama sayısı")
    parser.add_argument("--out-dir", default="experiments/results/full", help="Çıktı klasörü")
    parser.add_argument("--figures-dir", default=None, help="Grafiklerin kaydedileceği klasör (opsiyonel)")
    args = parser.parse_args()

    summary = run_full_experiment(
        data_path=args.data,
        qrels_path=args.qrels,
        weights_path=args.weights,
        out_dir=args.out_dir,
        scorers=tuple(args.scorers),
        grid_scorer=args.grid_scorer,
        grid_step=args.grid_step,
        k_folds=args.k_folds,
        figures_dir=args.figures_dir,
    )
    print(f"Tamamlandı -> {summary}")


if __name__ == "__main__":
    main()
