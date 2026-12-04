import pytest

from zonesearch.models import Zone
from zonesearch.scoring import (
    BooleanZoneScorer,
    TfIdfZoneScorer,
    ZoneWeights,
    get_scorer,
    weighted_zone_score,
)


def test_default_weights_match_spec():
    w = ZoneWeights()
    assert (w.title, w.brand, w.description, w.review) == (0.4, 0.3, 0.2, 0.1)


def test_weights_normalized_and_parsed():
    w = ZoneWeights.from_string("2,1,1,0").normalized()
    assert w.title == pytest.approx(0.5)
    assert sum(w.as_dict().values()) == pytest.approx(1.0)


def test_invalid_weights():
    with pytest.raises(ValueError):
        ZoneWeights(-1, 0, 0, 0)
    with pytest.raises(ValueError):
        ZoneWeights(0, 0, 0, 0)
    with pytest.raises(ValueError):
        ZoneWeights.from_dict({"price": 1})


def test_textbook_boolean_weighted_zone_score(tiny_index):
    # Manning Örnek 6.1: score = Σ g_i * s_i
    scores = BooleanZoneScorer("all").zone_scores(tiny_index, ["sony"], [0, 1])
    w = ZoneWeights()
    assert weighted_zone_score(scores[0], w) == pytest.approx(0.4 + 0.3)  # title + brand
    assert weighted_zone_score(scores[1], w) == pytest.approx(0.1)        # review


def test_boolean_fraction(tiny_index):
    s = BooleanZoneScorer("fraction").zone_scores(tiny_index, ["sony", "espresso"], [0])
    assert s[0][Zone.TITLE] == pytest.approx(0.5)


def test_tfidf_scores_in_unit_interval(tiny_index):
    s = TfIdfZoneScorer().zone_scores(tiny_index, ["sony", "kulaklik"], [0, 1, 2])
    for doc in s.values():
        for v in doc.values():
            assert 0.0 <= v <= 1.0 + 1e-9
    assert s[0][Zone.TITLE] > s[1][Zone.TITLE]


def test_get_scorer_unknown():
    with pytest.raises(ValueError):
        get_scorer("nope")
