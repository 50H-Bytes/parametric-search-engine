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


def test_bm25_and_bm25f_end_to_end(sample_engine):
    for scorer_name in ("bm25", "bm25f"):
        resp = sample_engine.search_with_stats("sony kulaklık", scorer=scorer_name, top_k=3)
        assert resp.scorer_name == scorer_name
        assert resp.latency_ms >= 0.0
        assert resp.total_candidates >= resp.filtered_count >= len(resp.results)
        assert {r.product.id for r in resp.results[:2]} == {"p001", "p002"}


def test_stock_and_exclude_brand_end_to_end(sample_engine):
    # p006 stokta yok (0), kulaklık kategorisinde
    all_res = sample_engine.search("kulaklık", top_k=20)
    in_stock_res = sample_engine.search("kulaklık stok:var", top_k=20)
    out_of_stock_res = sample_engine.search("kulaklık stok:yok", top_k=20)
    assert any(r.product.id == "p006" for r in all_res)
    assert all(r.product.id != "p006" for r in in_stock_res)
    assert [r.product.id for r in out_of_stock_res] == ["p006"]

    no_sony = sample_engine.search("kulaklık -marka:sony", top_k=20)
    assert all(r.product.brand.lower() != "sony" for r in no_sony)
