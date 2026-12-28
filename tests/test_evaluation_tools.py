"""Değerlendirme araçları testleri: qrels, pooling, agreement (κ) ve istatistiksel analiz."""

from __future__ import annotations

from collections import Counter
from pathlib import Path

import pytest

from zonesearch import Filters, SearchEngine, ZoneWeights
from zonesearch.evaluation import (
    JudgedQuery,
    breakdown_by_query_type,
    build_pool,
    cohens_kappa,
    ctr_sensitivity_analysis,
    evaluate_agreement,
    fleiss_kappa,
    kendall_tau,
    kfold_grid_search,
    load_pool,
    load_qrels,
    merge_qrels,
    paired_t_test,
    save_pool,
    save_qrels,
    wilcoxon_signed_rank,
)
from zonesearch.evaluation.experiment import evaluate, load_weight_sets

ROOT = Path(__file__).resolve().parent.parent
SAMPLE_PRODUCTS = ROOT / "data" / "sample" / "products.json"
SAMPLE_QRELS = ROOT / "data" / "sample" / "qrels.json"
APPLIANCES_QUERIES = ROOT / "data" / "qrels" / "queries_appliances.json"
WEIGHT_SETS = ROOT / "experiments" / "configs" / "weight_sets.json"


# --- qrels & sorgu kümesi ---


def test_appliances_query_draft_is_balanced() -> None:
    queries = load_qrels(APPLIANCES_QUERIES)
    assert len(queries) == 36
    counts = Counter(q.query_type for q in queries)
    assert counts == {"navigational": 12, "product_type": 12, "attribute": 12}
    filtered = [q for q in queries if not q.filters.is_empty()]
    assert len(filtered) >= 6


def test_save_and_load_qrels_roundtrip(tmp_path: Path) -> None:
    original = [
        JudgedQuery(
            id="q01",
            text="ice maker",
            query_type="product_type",
            filters=Filters.create(max_price=150, exclude_brands=["igloo"]),
            judgments={"p1": 2, "p2": 1},
        )
    ]
    out = tmp_path / "qrels_alize.json"
    save_qrels(original, out, annotator="alize", note="test")
    loaded = load_qrels(out)
    assert len(loaded) == 1
    assert loaded[0].id == "q01"
    assert loaded[0].query_type == "product_type"
    assert loaded[0].filters.max_price == 150
    assert loaded[0].filters.exclude_brands == frozenset({"igloo"})
    assert loaded[0].judgments == {"p1": 2, "p2": 1}


# --- pooling ---


def test_build_pool_deterministic_and_roundtrip(tmp_path: Path) -> None:
    engine = SearchEngine.from_file(SAMPLE_PRODUCTS)
    queries = load_qrels(SAMPLE_QRELS)[:3]
    weights = {"default": ZoneWeights(), "title_only": ZoneWeights(1.0, 0.0, 0.0, 0.0)}

    pool1 = build_pool(engine, queries, weights, scorers=("boolean", "tfidf"), depth=5, seed=42)
    pool2 = build_pool(engine, queries, weights, scorers=("boolean", "tfidf"), depth=5, seed=42)
    assert pool1 == pool2
    assert all(len(v) > 0 for v in pool1.values())

    path = tmp_path / "pool.json"
    save_pool(pool1, path)
    assert load_pool(path) == pool1


# --- agreement (Cohen's κ & Fleiss' κ) ---


def test_cohens_kappa_perfect_and_weighted() -> None:
    a = [0, 1, 2, 0, 1, 2, 2, 1]
    assert cohens_kappa(a, a) == pytest.approx(1.0)
    assert cohens_kappa(a, a, weighted=True) == pytest.approx(1.0)

    # 1 puanlık kaymalar kuadratik κ'da 2 puanlık kaymalardan daha az cezalandırılır
    b_close = [0, 1, 1, 0, 2, 2, 2, 1]
    b_far = [2, 1, 0, 0, 1, 2, 2, 1]
    assert cohens_kappa(a, b_close, weighted=True) > cohens_kappa(a, b_far, weighted=True)


def test_fleiss_kappa_perfect_and_partial() -> None:
    perfect = [[0, 0, 0], [1, 1, 1], [2, 2, 2], [2, 2, 2]]
    assert fleiss_kappa(perfect) == pytest.approx(1.0)

    mixed = [
        [2, 2, 2],
        [2, 2, 1],
        [1, 1, 1],
        [0, 0, 0],
        [0, 1, 0],
        [2, 1, 2],
    ]
    fk = fleiss_kappa(mixed)
    assert 0.4 < fk < 1.0


def test_evaluate_agreement_and_merge() -> None:
    q_alize = [JudgedQuery("q1", "ice maker", {"p1": 2, "p2": 1, "p3": 0})]
    q_mert = [JudgedQuery("q1", "ice maker", {"p1": 2, "p2": 2, "p3": 0})]
    q_yusuf = [JudgedQuery("q1", "ice maker", {"p1": 2, "p2": 1, "p3": 2})]

    report = evaluate_agreement({"alize": q_alize, "mert": q_mert, "yusuf": q_yusuf})
    assert report.num_items == 3
    assert report.exact_agreement == pytest.approx(1 / 3)
    assert report.disagreements[0].product_id == "p3"  # en büyük fark (0 vs 2) en üstte
    assert report.disagreements[0].spread == 2

    merged_maj = merge_qrels({"alize": q_alize, "mert": q_mert, "yusuf": q_yusuf}, strategy="majority")
    assert merged_maj[0].judgments == {"p1": 2, "p2": 1}  # p3 çoğunlukla 0 olduğu için yazılmaz


# --- istatistiksel testler, CTR duyarlılığı, k-fold CV ---


def test_wilcoxon_and_paired_t_test() -> None:
    same = [0.5, 0.6, 0.7, 0.8, 0.9, 0.4]
    assert wilcoxon_signed_rank(same, same).p_value == pytest.approx(1.0)
    assert paired_t_test(same, same).p_value == pytest.approx(1.0)

    better = [0.85, 0.90, 0.88, 0.92, 0.95, 0.80, 0.87, 0.91]
    base = [0.50, 0.55, 0.52, 0.60, 0.58, 0.48, 0.53, 0.57]
    w_res = wilcoxon_signed_rank(better, base)
    t_res = paired_t_test(better, base)
    assert w_res.significant_05
    assert t_res.significant_05
    assert w_res.mean_diff > 0
    assert t_res.t_statistic > 0


def test_kendall_tau_extremes() -> None:
    assert kendall_tau([1.0, 2.0, 3.0, 4.0], [10.0, 20.0, 30.0, 40.0]) == pytest.approx(1.0)
    assert kendall_tau([1.0, 2.0, 3.0, 4.0], [40.0, 30.0, 20.0, 10.0]) == pytest.approx(-1.0)


def test_ctr_sensitivity_and_kfold_and_breakdown() -> None:
    engine = SearchEngine.from_file(SAMPLE_PRODUCTS)
    raw_queries = load_qrels(SAMPLE_QRELS)
    queries = [
        JudgedQuery(
            id=q.id,
            text=q.text,
            judgments=q.judgments,
            filters=q.filters,
            query_type="navigational" if i % 2 == 0 else "product_type",
        )
        for i, q in enumerate(raw_queries)
    ]
    weights = load_weight_sets(WEIGHT_SETS)

    rows = ctr_sensitivity_analysis(engine, queries, weights, scorer="tfidf", etas=(0.5, 1.0, 1.5))
    assert len(rows) == 9  # 3 eta × 3 alpha preset
    baseline_rows = [r for r in rows if r.eta == 1.0 and r.alpha_name == "default"]
    assert baseline_rows[0].kendall_tau_vs_baseline == pytest.approx(1.0)

    kf = kfold_grid_search(engine, queries, scorer="tfidf", step=0.5, k_folds=3, seed=42)
    assert len(kf.folds) == 3
    assert len(kf.out_of_fold_per_query) == len(queries)

    run = evaluate(engine, queries, ZoneWeights(), scorer="tfidf")
    br = breakdown_by_query_type(run, queries)
    assert set(br.keys()) == {"navigational", "product_type"}
    assert "nDCG@10" in br["navigational"]
