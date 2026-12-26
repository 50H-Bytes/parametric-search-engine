import json

import pytest

from tests.conftest import SAMPLE
from zonesearch.cli import main


@pytest.fixture
def run(capsys):
    def _run(*argv):
        code = main([str(a) for a in argv])
        out = capsys.readouterr()
        return code, out.out, out.err

    return _run


def test_search_same_from_catalog_and_saved_index(run, tmp_path):
    idx = tmp_path / "i.gz"
    code, out, _ = run("index", "--data", SAMPLE, "--out", idx)
    assert code == 0 and "28 ürün" in out
    query = ("search", "kulaklık", "--max-price", 2000, "--json")
    from_catalog = json.loads(run(*query, "--data", SAMPLE)[1])
    assert from_catalog == json.loads(run(*query, "--index", idx)[1])
    assert {r["id"] for r in from_catalog} == {"p003", "p005"}


def test_index_conflicts_with_analyzer_options(run, tmp_path):
    code, _, err = run("search", "x", "--index", tmp_path / "i.gz", "--prefix-len", 5)
    assert code == 2 and "--index" in err


def test_missing_files_give_clean_error(run, tmp_path):
    assert run("stats", "--data", tmp_path / "yok.json")[0] == 2
    assert run("stats", "--index", tmp_path / "yok.gz")[0] == 2


def test_stats(run):
    code, out, _ = run("stats", "--data", SAMPLE)
    assert code == 0 and json.loads(out)["num_docs"] == 28
