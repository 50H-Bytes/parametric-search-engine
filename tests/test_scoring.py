import pytest

from zonesearch.models import Zone
from zonesearch.scoring import (
    BM25FScorer,
    BM25ZoneScorer,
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


def test_bm25_zone_scores_bounds_and_order(tiny_index):
    scorer = BM25ZoneScorer()
    s = scorer.zone_scores(tiny_index, ["sony", "kulaklik"], [0, 1, 2])
    for doc in s.values():
        for v in doc.values():
            assert 0.0 <= v <= 1.0 + 1e-9
    assert s[0][Zone.TITLE] > s[1][Zone.TITLE]
    assert s[0][Zone.BRAND] > 0.0
    assert s[1][Zone.REVIEW] > 0.0


def test_bm25f_scores_attribution_and_weight_effect(tiny_index):
    scorer = BM25FScorer()
    default_w = ZoneWeights(0.4, 0.3, 0.2, 0.1)
    scored = scorer.score_documents(tiny_index, ["sony"], [0, 1, 2], default_w)

    # Normalizasyon ve bölge katkılarının toplamı
    for score, contribs in scored.values():
        assert 0.0 <= score <= 1.0 + 1e-9
        assert sum(contribs.values()) == pytest.approx(score)

    # Varsayılan ağırlıklarla Sony ürünü (title+brand) > JBL (sadece review)
    assert scored[0][0] > scored[1][0]
    assert scored[2][0] == 0.0

    # Yorum ağırlığını baskın yapınca review eşleşmesi öne geçmeli
    review_heavy = ZoneWeights(0.05, 0.05, 0.05, 0.85)
    scored_rev = scorer.score_documents(tiny_index, ["sony"], [0, 1], review_heavy)
    assert scored_rev[1][0] > scored_rev[0][0]


def test_bm25f_raw_and_normalized_preserve_ranking(sample_engine):
    idx = sample_engine.index
    terms = idx.analyzer("kablosuz kulaklık")
    docs = sorted(idx.candidates(terms))
    w = ZoneWeights()
    norm = BM25FScorer(normalize=True).score_documents(idx, terms, docs, w)
    raw = BM25FScorer(normalize=False).score_documents(idx, terms, docs, w)
    norm_order = sorted(docs, key=lambda d: (-norm[d][0], d))
    raw_order = sorted(docs, key=lambda d: (-raw[d][0], d))
    assert norm_order == raw_order


def test_bm25_invalid_hyperparams():
    with pytest.raises(ValueError):
        BM25ZoneScorer(k1=-0.5)
    with pytest.raises(ValueError):
        BM25ZoneScorer(b=1.5)
    with pytest.raises(ValueError):
        BM25FScorer(b_per_zone={Zone.TITLE: -0.1})


def test_get_scorer_bm25_variants():
    assert get_scorer("bm25").name == "bm25"
    assert get_scorer("bm25f").name == "bm25f"
