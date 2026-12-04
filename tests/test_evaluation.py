import pytest

from zonesearch.evaluation import (
    PositionBasedModel,
    average_precision,
    ndcg_at_k,
    precision_at_k,
    recall_at_k,
    reciprocal_rank,
)
from zonesearch.evaluation.experiment import evaluate, simplex_grid
from zonesearch.evaluation.qrels import load_qrels
from zonesearch.scoring import ZoneWeights

RANKED = ["d1", "d2", "d3", "d4"]
J = {"d1": 2, "d3": 1, "d9": 2}


def test_binary_metrics():
    assert precision_at_k(RANKED, J, 2) == 0.5
    assert recall_at_k(RANKED, J, 4) == pytest.approx(2 / 3)
    assert reciprocal_rank(["x", "d3"], J) == 0.5
    assert average_precision(RANKED, J) == pytest.approx((1 / 1 + 2 / 3) / 3)


def test_ndcg_perfect_and_bounds():
    assert ndcg_at_k(["d1", "d9", "d3"], J, 3) == pytest.approx(1.0)
    assert 0 < ndcg_at_k(RANKED, J, 4) < 1


def test_click_model():
    cm = PositionBasedModel(eta=1.0, attractiveness={0: 0.0, 1: 0.5, 2: 1.0})
    assert cm.click_probabilities(["d1", "d3"], J) == [1.0, 0.25]
    assert cm.expected_ctr(["d1"], J) == 1.0
    assert cm.expected_clicks(["d1", "d3"], J) == 1.25


def test_simplex_grid_sums_to_one():
    grid = list(simplex_grid(0.5))
    assert len(grid) == 10  # C(2+3, 3)
    for _, w in grid:
        assert sum(w.as_dict().values()) == pytest.approx(1.0)


def test_evaluate_on_sample(sample_engine):
    from tests.conftest import ROOT

    queries = load_qrels(ROOT / "data" / "sample" / "qrels.json")
    run = evaluate(sample_engine, queries, ZoneWeights(), "tfidf")
    assert set(run.per_query) == {q.id for q in queries}
    assert 0 < run.metrics["nDCG@10"] <= 1
