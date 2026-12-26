import sys

import pytest

from zonesearch import stemming
from zonesearch.text import Analyzer


def test_turkish_inflections_share_a_stem():
    a = Analyzer(stemmer="snowball-tr")
    assert a("bilgisayar") == a("bilgisayarı")
    assert a("kulaklık") == a("KULAKLIĞIM") == ["kulaklik"]


def test_english_stemmer_handles_uppercase_i():
    a = Analyzer(stemmer="snowball-en")
    assert a("WASHING MACHINES") == a("washing machine") == ["wash", "machin"]


def test_no_stemming_by_default():
    assert Analyzer()("bilgisayarı") == ["bilgisayari"]


def test_invalid_combinations():
    with pytest.raises(ValueError, match="Bilinmeyen"):
        Analyzer(stemmer="zemberek")
    with pytest.raises(ValueError, match="birlikte"):
        Analyzer(stemmer="snowball-tr", prefix_len=5)
    with pytest.raises(ValueError):
        Analyzer(prefix_len=0)


def test_missing_package_gives_clear_error(monkeypatch):
    stemming._load.cache_clear()
    monkeypatch.setitem(sys.modules, "snowballstemmer", None)
    with pytest.raises(ValueError, match="pip install"):
        Analyzer(stemmer="snowball-tr")
