import gzip
import json

import pytest

from tests.conftest import SAMPLE
from zonesearch import Analyzer, SearchEngine, ZoneIndex
from zonesearch.models import Product, Zone
from zonesearch.scoring import SCORERS
from zonesearch.storage import decode_postings, encode_postings


def test_gap_encoding_round_trip():
    postings = {3: 2, 7: 1, 12: 4}
    assert encode_postings(postings) == [3, 2, 4, 1, 5, 4]
    assert decode_postings([3, 2, 4, 1, 5, 4]) == postings
    assert decode_postings(encode_postings({0: 1})) == {0: 1}
    assert decode_postings([]) == {}


@pytest.mark.parametrize(
    "options", [{}, {"fold_ascii": False}, {"prefix_len": 5}, {"stemmer": "snowball-tr"}]
)
@pytest.mark.parametrize("scorer", sorted(SCORERS))
def test_loaded_index_gives_identical_results(tmp_path, options, scorer):
    built = SearchEngine.from_file(SAMPLE, analyzer=Analyzer(**options), scorer=scorer)
    built.index.save(tmp_path / "alt" / "i.gz")
    loaded = SearchEngine.from_index(tmp_path / "alt" / "i.gz", scorer=scorer)
    assert loaded.index.analyzer == built.index.analyzer
    assert loaded.index.stats() == built.index.stats()
    assert loaded.index._global_df == built.index._global_df
    queries = (
        "sony kulaklık", "sessiz süpürge fiyat:<10000", "oyun bilgisayarı -marka:lenovo",
        "puan:>=4.7", "kulaklık stok:var", 'kategori:"Ev & Yaşam"', "stok:yok",
    )
    for q in queries:
        if scorer != "boolean-all":  # tüm terimleri tek bölgede arar, bazı sorgularda sonuç vermez
            assert built.search(q), f"sorgu hiçbir şeyi sınamıyor: {q}"
        assert loaded.search(q, top_k=None) == built.search(q, top_k=None)


def test_products_can_be_added_after_loading(tmp_path, tiny_index):
    tiny_index.save(tmp_path / "i.gz")
    index = ZoneIndex.load(tmp_path / "i.gz")
    assert index.add(Product(id="yeni", title="Philips Ütü", brand="Philips")) == 3
    assert index.df(Zone.BRAND, "philips") == 2
    assert index.global_df("philips") == 2
    assert [r.product.id for r in SearchEngine(index).search("marka:philips")] == ["c", "yeni"]
    with pytest.raises(ValueError):
        index.add(Product(id="a", title="x"))


def test_custom_zones_preserved(tmp_path, tiny_products):
    ZoneIndex(zones=[Zone.TITLE]).add_all(tiny_products).save(tmp_path / "i.gz")
    assert ZoneIndex.load(tmp_path / "i.gz").zones == (Zone.TITLE,)


def test_same_index_same_bytes_and_no_temp_file(tmp_path, tiny_index):
    tiny_index.save(tmp_path / "1.gz")
    tiny_index.save(tmp_path / "2.gz")
    assert (tmp_path / "1.gz").read_bytes() == (tmp_path / "2.gz").read_bytes()
    assert len(list(tmp_path.iterdir())) == 2


@pytest.mark.parametrize("content", [b"", b"duz metin", gzip.compress(b"[1]"), gzip.compress(b"{}x")])
def test_invalid_file_rejected(tmp_path, content):
    f = tmp_path / "i.gz"
    f.write_bytes(content)
    with pytest.raises(ValueError, match="Geçerli bir indeks"):
        ZoneIndex.load(f)


def test_truncated_file_and_wrong_version_rejected(tmp_path, tiny_index):
    f = tmp_path / "i.gz"
    tiny_index.save(f)
    data = json.loads(gzip.decompress(f.read_bytes()))
    f.write_bytes(f.read_bytes()[:-20])
    with pytest.raises(ValueError, match="Geçerli bir indeks"):
        ZoneIndex.load(f)
    f.write_bytes(gzip.compress(json.dumps(data | {"version": 99}).encode()))
    with pytest.raises(ValueError, match="sürümü uyumsuz"):
        ZoneIndex.load(f)
