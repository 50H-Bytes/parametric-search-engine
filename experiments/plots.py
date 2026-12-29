"""Deney sonuçlarından rapor grafikleri üretme (Görev 3.7).

Kullanım:
    python experiments/plots.py --results-dir experiments/results/full --out-dir docs/report/figures
"""

from __future__ import annotations

import argparse
import csv
from collections import defaultdict
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


def _read_csv_rows(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def plot_weight_sets_bar(
    summary_csv: str | Path,
    out_path: str | Path,
    *,
    metric: str = "nDCG@10",
) -> Path:
    """Ağırlık seti × skorlayıcı gruplu çubuk grafiği."""
    rows = _read_csv_rows(Path(summary_csv))
    if not rows:
        raise ValueError(f"Boş CSV: {summary_csv}")

    scorers = sorted({r["scorer"] for r in rows})
    by_weight: dict[str, dict[str, float]] = defaultdict(dict)
    for r in rows:
        by_weight[r["name"]][r["scorer"]] = float(r[metric])

    # Ortalama skora göre azalan sırada diz
    weight_names = sorted(
        by_weight.keys(),
        key=lambda n: -sum(by_weight[n].values()) / max(len(by_weight[n]), 1),
    )

    x = np.arange(len(weight_names))
    n_scorers = len(scorers)
    width = 0.8 / max(n_scorers, 1)

    fig, ax = plt.subplots(figsize=(max(9, len(weight_names) * 1.1), 5.2))
    for i, scorer in enumerate(scorers):
        vals = [by_weight[w].get(scorer, 0.0) for w in weight_names]
        offset = (i - (n_scorers - 1) / 2) * width
        bars = ax.bar(x + offset, vals, width=width * 0.92, label=scorer)
        for bar, val in zip(bars, vals, strict=True):
            ax.text(
                bar.get_x() + bar.get_width() / 2,
                val + 0.01,
                f"{val:.2f}",
                ha="center",
                va="bottom",
                fontsize=7.5,
                rotation=90 if n_scorers >= 4 else 0,
            )

    ax.set_xticks(x)
    ax.set_xticklabels(weight_names, rotation=22, ha="right")
    ax.set_ylabel(metric)
    ax.set_ylim(0, min(1.12, max(float(r[metric]) for r in rows) + 0.16))
    ax.set_title(f"Ağırlık Setleri × Skorlayıcılar ({metric})")
    ax.legend(title="Skorlayıcı", frameon=True, loc="upper left", bbox_to_anchor=(1.01, 1.0))
    ax.grid(axis="y", linestyle="--", alpha=0.35)
    fig.tight_layout()

    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=200)
    plt.close(fig)
    return out


def plot_simplex_heatmap(
    grid_csv: str | Path,
    out_path: str | Path,
    *,
    metric: str = "nDCG@10",
    fixed_review: float = 0.1,
    scorer: str | None = None,
) -> Path:
    """Simplex ızgarasında sabit review ağırlığı dilimi için Title × Brand ısı haritası."""
    rows = _read_csv_rows(Path(grid_csv))
    if scorer is not None:
        rows = [r for r in rows if r["scorer"] == scorer]
    elif rows:
        scorer = rows[0]["scorer"]

    slice_rows = [r for r in rows if abs(float(r["review"]) - fixed_review) <= 1e-6]
    if not slice_rows:
        raise ValueError(f"review={fixed_review} için satır bulunamadı: {grid_csv}")

    titles = sorted({round(float(r["title"]), 4) for r in slice_rows})
    brands = sorted({round(float(r["brand"]), 4) for r in slice_rows})
    t_idx = {v: i for i, v in enumerate(titles)}
    b_idx = {v: i for i, v in enumerate(brands)}

    mat = np.full((len(brands), len(titles)), np.nan)
    for r in slice_rows:
        t = round(float(r["title"]), 4)
        b = round(float(r["brand"]), 4)
        mat[b_idx[b], t_idx[t]] = float(r[metric])

    fig, ax = plt.subplots(figsize=(7.5, 6.2))
    cmap = plt.get_cmap("YlGnBu").copy()
    cmap.set_bad(color="#f0f0f0")
    im = ax.imshow(mat, origin="lower", cmap=cmap, aspect="auto")
    cbar = fig.colorbar(im, ax=ax)
    cbar.set_label(metric)

    valid_vals = mat[~np.isnan(mat)]
    mid = (float(np.min(valid_vals)) + float(np.max(valid_vals))) / 2.0 if len(valid_vals) else 0.5
    best_val = float(np.max(valid_vals)) if len(valid_vals) else 0.0

    for bi in range(len(brands)):
        for ti in range(len(titles)):
            val = mat[bi, ti]
            if np.isnan(val):
                continue
            is_best = abs(val - best_val) < 1e-6
            ax.text(
                ti,
                bi,
                f"{val:.2f}",
                ha="center",
                va="center",
                fontsize=7.5,
                fontweight="bold" if is_best else "normal",
                color="white" if val > mid else "black",
            )

    ax.set_xticks(range(len(titles)))
    ax.set_xticklabels([f"{t:.1f}" for t in titles])
    ax.set_yticks(range(len(brands)))
    ax.set_yticklabels([f"{b:.1f}" for b in brands])
    ax.set_xlabel("Title ağırlığı")
    ax.set_ylabel("Brand ağırlığı")
    ax.set_title(
        f"Simplex Izgarası — {metric} (review={fixed_review:.1f}, "
        f"description=1−T−B−{fixed_review:.1f}, {scorer})"
    )
    fig.tight_layout()

    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=200)
    plt.close(fig)
    return out


def plot_query_type_breakdown(
    breakdown_csv: str | Path,
    out_path: str | Path,
    *,
    metric: str = "nDCG@10",
) -> Path:
    """Sorgu tipine göre (navigational / product_type / attribute) ağırlık seti karşılaştırması."""
    rows = _read_csv_rows(Path(breakdown_csv))
    if not rows:
        raise ValueError(f"Boş CSV: {breakdown_csv}")

    qtypes = sorted({r["query_type"] for r in rows})
    weights = list(dict.fromkeys(r["weight_set"] for r in rows))
    lookup = {(r["weight_set"], r["query_type"]): float(r[metric]) for r in rows}

    x = np.arange(len(qtypes))
    n_w = len(weights)
    width = 0.8 / max(n_w, 1)

    fig, ax = plt.subplots(figsize=(8.8, 4.8))
    for i, wname in enumerate(weights):
        vals = [lookup.get((wname, qt), 0.0) for qt in qtypes]
        offset = (i - (n_w - 1) / 2) * width
        ax.bar(x + offset, vals, width=width * 0.9, label=wname)

    ax.set_xticks(x)
    ax.set_xticklabels(qtypes)
    ax.set_ylabel(metric)
    ax.set_ylim(0, 1.08)
    ax.set_title(f"Sorgu Tipine Göre Kırılım ({metric})")
    ax.legend(title="Ağırlık Seti", fontsize=8, ncol=2)
    ax.grid(axis="y", linestyle="--", alpha=0.35)
    fig.tight_layout()

    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=200)
    plt.close(fig)
    return out


def plot_ctr_sensitivity(
    sensitivity_csv: str | Path,
    out_path: str | Path,
) -> Path:
    """PBM (η × α) duyarlılık analizinde Kendall's τ sıralama kararlılığı ısı haritası."""
    rows = _read_csv_rows(Path(sensitivity_csv))
    if not rows:
        raise ValueError(f"Boş CSV: {sensitivity_csv}")

    etas = sorted({float(r["eta"]) for r in rows})
    alphas = list(dict.fromkeys(r["alpha_name"] for r in rows))
    e_idx = {v: i for i, v in enumerate(etas)}
    a_idx = {v: i for i, v in enumerate(alphas)}

    mat = np.full((len(etas), len(alphas)), np.nan)
    for r in rows:
        mat[e_idx[float(r["eta"])], a_idx[r["alpha_name"]]] = float(r["kendall_tau"])

    fig, ax = plt.subplots(figsize=(6.2, 4.6))
    im = ax.imshow(mat, vmin=0.0, vmax=1.0, cmap="Greens", aspect="auto")
    cbar = fig.colorbar(im, ax=ax)
    cbar.set_label("Kendall's τ (varsayılana göre)")

    for i in range(len(etas)):
        for j in range(len(alphas)):
            val = mat[i, j]
            if not np.isnan(val):
                ax.text(
                    j,
                    i,
                    f"{val:.3f}",
                    ha="center",
                    va="center",
                    fontsize=10,
                    fontweight="bold",
                    color="white" if val > 0.65 else "black",
                )

    ax.set_xticks(range(len(alphas)))
    ax.set_xticklabels(alphas)
    ax.set_yticks(range(len(etas)))
    ax.set_yticklabels([f"η = {e:g}" for e in etas])
    ax.set_xlabel("Çekicilik (α) senaryosu")
    ax.set_ylabel("İnceleme bozunumu (η)")
    ax.set_title("CTR Duyarlılık Analizi — Ağırlık Sıralaması Kararlılığı")
    fig.tight_layout()

    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=200)
    plt.close(fig)
    return out


def generate_all_plots(
    results_dir: str | Path,
    out_dir: str | Path,
    *,
    fixed_review: float = 0.1,
) -> list[Path]:
    """`run_full_experiment.py` çıktılarından mevcut tüm rapor grafiklerini üretir."""
    res = Path(results_dir)
    out = Path(out_dir)
    created: list[Path] = []

    ws_csv = res / "weight_sets" / "summary.csv"
    if ws_csv.exists():
        created.append(plot_weight_sets_bar(ws_csv, out / "weight_sets_ndcg.png", metric="nDCG@10"))
        created.append(plot_weight_sets_bar(ws_csv, out / "weight_sets_ctr.png", metric="ExpCTR@10"))

    grid_csv = res / "grid" / "summary.csv"
    if grid_csv.exists():
        created.append(
            plot_simplex_heatmap(
                grid_csv, out / "simplex_heatmap_ndcg.png", metric="nDCG@10", fixed_review=fixed_review
            )
        )

    qt_csv = res / "query_type_breakdown.csv"
    if qt_csv.exists():
        created.append(plot_query_type_breakdown(qt_csv, out / "query_type_breakdown.png", metric="nDCG@10"))

    ctr_csv = res / "ctr_sensitivity.csv"
    if ctr_csv.exists():
        created.append(plot_ctr_sensitivity(ctr_csv, out / "ctr_sensitivity_tau.png"))

    return created


def main() -> None:
    parser = argparse.ArgumentParser(description="Deney sonuçlarından rapor grafikleri üretir.")
    parser.add_argument("--results-dir", default="experiments/results/full", help="Deney çıktı klasörü")
    parser.add_argument("--out-dir", default="docs/report/figures", help="Grafik çıktı klasörü")
    parser.add_argument("--fixed-review", type=float, default=0.1, help="Isı haritası için sabit review")
    args = parser.parse_args()

    paths = generate_all_plots(args.results_dir, args.out_dir, fixed_review=args.fixed_review)
    for p in paths:
        print(f"Oluşturuldu: {p}")


if __name__ == "__main__":
    main()
