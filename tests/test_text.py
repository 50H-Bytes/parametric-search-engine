from zonesearch.text import Analyzer, turkish_lower


def test_turkish_lower_dotted_and_dotless_i():
    assert turkish_lower("IŞIK İstanbul") == "ışık istanbul"


def test_ascii_folding_makes_variants_match():
    a = Analyzer()
    assert a("Kulaklık") == a("kulaklik") == ["kulaklik"]


def test_apostrophe_suffix_removed():
    assert Analyzer()("Sony'den aldım") == ["sony", "aldim"]


def test_stopwords_removed():
    assert Analyzer()("kulaklık ve kılıf için") == ["kulaklik", "kilif"]


def test_prefix_stemming():
    a = Analyzer(prefix_len=5)
    assert a("oyuncu oyun") == ["oyunc", "oyun"]
    assert a("bilgisayarı bilgisayar") == ["bilgi", "bilgi"]


def test_no_fold():
    assert Analyzer(fold_ascii=False)("Kulaklık") == ["kulaklık"]


def test_opening_quote_is_not_a_suffix():
    assert Analyzer()("'sessiz' mod") == ["sessiz", "mod"]


def test_uppercase_english_stopword_removed():
    assert Analyzer()("Made IN Turkey") == ["made", "turkey"]
