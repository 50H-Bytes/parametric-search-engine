import importlib.util
import json

import pytest

from tests.conftest import ROOT
from zonesearch import SearchEngine

SCRIPT = ROOT / "scripts" / "prepare_amazon2023.py"
spec = importlib.util.spec_from_file_location(SCRIPT.stem, SCRIPT)
prep = importlib.util.module_from_spec(spec)
spec.loader.exec_module(prep)


def meta(asin, **kw):
    base = {
        "parent_asin": asin, "title": f"Ice Maker {asin}", "price": 99.5, "average_rating": 4.1,
        "rating_number": 50, "store": "Acme", "categories": ["Appliances", "Ice Makers"],
        "features": ["Fast &amp; quiet"], "description": ["Makes ice."],
        "details": {"Brand": "ACME", "Color": "Red", "Best Sellers Rank": {"Appliances": 1}},
    }
    return base | kw


def review(asin, text, votes=0):
    return {"parent_asin": asin, "title": "Review", "text": text, "helpful_vote": votes,
            "verified_purchase": True, "timestamp": 1}


@pytest.fixture
def raw(tmp_path):
    metas = [
        meta("A"),
        meta("B", title="ice maker a", rating_number=80),  # A ile aynı ilan, daha çok puanlı
        meta("C", price=None),
        meta("D", rating_number=1),
        meta("E", store=None, details={}),
        meta("F", categories=[]),
        meta("G", title=" "),
        meta("H", title="Range Hood"),
    ]
    reviews = [review("H", f"useful review number {i}", votes=i) for i in range(10)]
    reviews.append(review("ZZ", "unknown product review"))
    paths = tmp_path / "meta.jsonl", tmp_path / "reviews.jsonl"
    for path, rows in zip(paths, (metas, reviews), strict=True):
        path.write_text("\n".join(map(json.dumps, rows)), encoding="utf-8")
    return paths


def test_prepare_end_to_end(raw, tmp_path):
    out = tmp_path / "processed" / "catalog.jsonl"
    report = prep.prepare(*raw, out, max_reviews=3)
    rows = [json.loads(line) for line in out.read_text(encoding="utf-8").splitlines()]
    assert [r["id"] for r in rows] == ["B", "H"]
    assert report["uygun cihaz"] == 2 and report["elenen: yinelenen ilan"] == 1
    assert rows[1]["reviews"] == [f"Review. useful review number {i}" for i in (9, 8, 7)]
    assert rows[1]["brand"] == "ACME"
    assert rows[1]["description"] == "Fast & quiet Makes ice."
    assert rows[1]["specs"] == {"Color": "Red"}

    engine = SearchEngine.from_file(out)
    assert engine.search("range hood")[0].product.id == "H"


def test_sampling_is_reproducible(tmp_path):
    path = tmp_path / "meta.jsonl"
    path.write_text("\n".join(json.dumps(meta(f"P{i}")) for i in range(50)), encoding="utf-8")
    first, _ = prep.select_ids(path, 10, 5, 0.5, seed=1)
    assert len(first) == 10
    assert first == prep.select_ids(path, 10, 5, 0.5, seed=1)[0]
    assert first != prep.select_ids(path, 10, 5, 0.5, seed=2)[0]


@pytest.mark.parametrize(
    "sample,share,expected",
    [(100, 0.5, (10, 10)), (10, 0.5, (5, 5)), (100, 0, (10, 0)), (100, 1, (10, 40))],
)
def test_parts_share_is_limited(tmp_path, sample, share, expected):
    parts = ["Appliances", "Parts & Accessories"]
    metas = [meta(f"D{i}") for i in range(10)] + [meta(f"P{i}", categories=parts) for i in range(40)]
    path = tmp_path / "meta.jsonl"
    path.write_text("\n".join(map(json.dumps, metas)), encoding="utf-8")
    ids, _ = prep.select_ids(path, sample, 5, share, seed=1)
    assert (sum(i[0] == "D" for i in ids), sum(i[0] == "P" for i in ids)) == expected
