from zonesearch import Filters


def test_filters_price_brand_category(tiny_products):
    a, b, c = tiny_products
    f = Filters.create(max_price=2000)
    assert [p.id for p in tiny_products if f.matches(p)] == ["b"]
    assert Filters.create(brands=["SONY"]).matches(a)
    assert Filters.create(categories=["kulaklik"]).matches(b)       # alt seviye
    assert Filters.create(categories=["Ev & Yaşam"]).matches(c)      # üst seviye
    assert not Filters.create(categories=["kahve"]).matches(c)       # kısmi kelime değil


def test_merge_overrides_only_set_fields():
    base = Filters.create(min_price=10, brands=["sony"])
    merged = base.merge(Filters.create(max_price=100))
    assert (merged.min_price, merged.max_price, merged.brands) == (10, 100, frozenset({"sony"}))


def test_brand_weight_ranks_real_brand_first(tiny_engine):
    results = tiny_engine.search("sony")
    assert [r.product.id for r in results] == ["a", "b"]


def test_inline_filters(tiny_engine):
    results = tiny_engine.search("kulaklık fiyat:<2000")
    assert [r.product.id for r in results] == ["b"]


def test_filter_only_query_browses_by_rating(tiny_engine):
    results = tiny_engine.search("fiyat:>1000")
    assert [r.product.id for r in results] == ["c", "a", "b"]


def test_sample_catalog_smoke(sample_engine):
    top = sample_engine.search("sony kulaklık", top_k=2)
    assert {r.product.id for r in top} == {"p001", "p002"}
