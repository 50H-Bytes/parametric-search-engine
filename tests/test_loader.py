import json

import pytest

from zonesearch.loader import load_products, product_from_record


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("1.299,90 TL", 1299.90),
        ("$1,299.99", 1299.99),
        ("12.999 TL", 12999),
        ("1.299.900", 1299900),
        ("12,99", 12.99),
        ("$14.99", 14.99),
        ("250 TL.", 250),
        (49999, 49999),
        ("", None),
        (None, None),
        ("fiyat yok", None),
    ],
)
def test_price_formats(raw, expected):
    assert product_from_record({"id": 1, "title": "t", "price": raw}).price == expected


def test_rating_is_never_read_as_thousands():
    assert product_from_record({"id": 1, "rating": "4.333"}).rating == 4.333


def test_json_jsonl_csv_give_same_products(tmp_path):
    rec = {"id": "p1", "title": "Kulaklık", "price": 100, "specs": {"RAM": "8 GB"},
           "reviews": ["iyi", "ucuz"]}
    (tmp_path / "a.json").write_text(json.dumps({"products": [rec]}), encoding="utf-8")
    (tmp_path / "a.jsonl").write_text(json.dumps(rec) + "\n\n", encoding="utf-8")
    (tmp_path / "a.csv").write_text(
        "id,title,price,specs,reviews\np1,Kulaklık,100,RAM=8 GB,iyi|ucuz\n", encoding="utf-8"
    )
    loaded = [load_products(tmp_path / f"a.{ext}") for ext in ("json", "jsonl", "csv")]
    assert loaded[0] == loaded[1] == loaded[2]


def test_field_map_and_extra():
    p = product_from_record({"asin": "x", "name": "Fan", "renk": "mavi"}, {"id": "asin", "title": "name"})
    assert (p.id, p.title, p.extra) == ("x", "Fan", {"renk": "mavi"})


def test_unsupported_suffix(tmp_path):
    f = tmp_path / "a.xml"
    f.write_text("<x/>")
    with pytest.raises(ValueError):
        load_products(f)


def test_rating_count_with_thousands_separator():
    assert product_from_record({"id": 1, "rating_count": "1,299"}).rating_count == 1299
