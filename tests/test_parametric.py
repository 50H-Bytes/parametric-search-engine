"""ParametricIndex birim testleri ve Filters.matches() denklik doğrulaması."""

import pytest

from zonesearch import Filters, ZoneIndex
from zonesearch.models import Product


@pytest.fixture
def parametric_index() -> ZoneIndex:
    products = [
        Product(
            id="p1", title="Sony Kulaklık", brand="Sony",
            category="Elektronik > Kulaklık", price=3000, rating=4.7, stock=10,
        ),
        Product(
            id="p2", title="JBL Kulaklık", brand="JBL",
            category="Elektronik > Kulaklık", price=1500, rating=4.2, stock=0,
        ),
        Product(
            id="p3", title="Philips Kahve Makinesi", brand="Philips",
            category="Ev & Yaşam > Kahve Makinesi", price=6000, rating=4.8, stock=5,
        ),
        Product(
            id="p4", title="Bilinmeyen Stoklu Ürün", brand="Sony",
            category="Elektronik > Telefon", price=9000, rating=3.9, stock=None,
        ),
    ]
    return ZoneIndex().add_all(products)


def test_price_and_rating_range(parametric_index):
    pi = parametric_index.parametric
    assert pi.price_range(1500, 3000) == {0, 1}
    assert pi.price_range(min_price=5000) == {2, 3}
    assert pi.price_range(max_price=1499) == set()
    assert pi.min_rating_docs(4.5) == {0, 2}


def test_stock_and_negation_filters(parametric_index):
    pi = parametric_index.parametric
    assert pi.filter_doc_ids(Filters.create(in_stock=True)) == {0, 2}
    assert pi.filter_doc_ids(Filters.create(in_stock=False)) == {1}
    assert pi.filter_doc_ids(Filters.create(exclude_brands=["sony"])) == {1, 2}
    assert pi.filter_doc_ids(
        Filters.create(categories=["elektronik"], exclude_categories=["telefon"])
    ) == {0, 1}


@pytest.mark.parametrize(
    "filters",
    [
        Filters.create(min_price=1000, max_price=10000),
        Filters.create(min_rating=4.5, in_stock=True),
        Filters.create(categories=["Elektronik"], exclude_brands=["Apple", "Samsung"]),
        Filters.create(brands=["Sony", "JBL"], max_price=5000, in_stock=True),
        Filters.create(in_stock=False),
        Filters.create(categories=["Kulaklık"], exclude_categories=["Telefon"]),
    ],
)
def test_parametric_index_matches_linear_filter(sample_engine, filters):
    """ParametricIndex sonuçları lineer Filters.matches() ile birebir aynı olmalı."""
    products = sample_engine.index.products
    expected = {i for i, p in enumerate(products) if filters.matches(p)}
    actual = sample_engine.index.parametric.filter_doc_ids(filters)
    assert actual == expected
