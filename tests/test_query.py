import pytest

from zonesearch.query import parse_query, parse_range


@pytest.mark.parametrize(
    "value,expected",
    [
        ("100-500", (100, 500)),
        ("100..500", (100, 500)),
        (">=100", (100, None)),
        (">100", (100, None)),
        ("<500", (None, 500)),
        ("-500", (None, 500)),
        ("100-", (100, None)),
        ("250", (250, 250)),
        ("99,90-150", (99.9, 150)),
    ],
)
def test_parse_range(value, expected):
    assert parse_range(value) == expected


def test_parse_query_mixed():
    q = parse_query('kablosuz kulaklık marka:sony marka:jbl fiyat:1000-5000 puan:>=4 '
                    'kategori:"Elektronik > Kulaklık"')
    assert q.text == "kablosuz kulaklık"
    f = q.filters
    assert (f.min_price, f.max_price, f.min_rating) == (1000, 5000, 4)
    assert f.brands == {"sony", "jbl"}
    assert f.categories == {"elektronik kulaklik"}


def test_unknown_key_kept_as_text():
    assert parse_query("renk:siyah telefon").text == "renk:siyah telefon"


def test_invalid_value_raises():
    with pytest.raises(ValueError):
        parse_query("fiyat:ucuz")
    with pytest.raises(ValueError):
        parse_query("stok:belirsiz")
    with pytest.raises(ValueError):
        parse_query("-fiyat:100-500")


def test_stock_and_negation_syntax():
    q = parse_query("kulaklık -marka:jbl -kategori:telefon stok:var")
    assert q.text == "kulaklık"
    assert q.filters.in_stock is True
    assert q.filters.exclude_brands == {"jbl"}
    assert q.filters.exclude_categories == {"telefon"}

    q_out = parse_query("laptop stok:yok")
    assert q_out.filters.in_stock is False

    q_neg_stock = parse_query("laptop -stok:var")
    assert q_neg_stock.filters.in_stock is False
