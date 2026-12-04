import pytest

from zonesearch.models import Product, Zone


def test_postings_are_per_zone(tiny_index):
    # "sony" title+brand'de a; review'da b (Sony'den -> sony)
    assert set(tiny_index.postings(Zone.BRAND, "sony")) == {0}
    assert set(tiny_index.postings(Zone.TITLE, "sony")) == {0}
    assert set(tiny_index.postings(Zone.REVIEW, "sony")) == {1}


def test_df_idf(tiny_index):
    assert tiny_index.df(Zone.TITLE, "kulaklik") == 2
    assert tiny_index.idf(Zone.TITLE, "yokboyle") == 0.0


def test_candidates_union_over_zones(tiny_index):
    assert tiny_index.candidates(["sony"]) == {0, 1}


def test_duplicate_id_rejected(tiny_index):
    with pytest.raises(ValueError):
        tiny_index.add(Product(id="a", title="x"))


def test_specs_go_to_description_zone():
    p = Product(id="x", title="t", description="d", specs={"RAM": "16 GB"})
    assert p.zone_text(Zone.DESCRIPTION) == "d RAM 16 GB"
