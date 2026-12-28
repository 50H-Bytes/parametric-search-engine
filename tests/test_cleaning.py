from zonesearch.cleaning import Review, clean_text, normalize_category, select_reviews, unify_spellings


def test_clean_text_html_and_whitespace():
    assert clean_text("Tom &amp; Jerry<br />\n  <b>yeni</b>") == "Tom & Jerry yeni"
    assert clean_text(None) == ""


def test_clean_text_keeps_literal_comparison_signs():
    assert clean_text("ağırlık &lt;5 kg&gt; ve 3 < 4") == "ağırlık <5 kg> ve 3 < 4"


def test_clean_text_truncates_on_word_boundary():
    assert clean_text("bir iki üç", 7) == "bir iki"
    assert clean_text("bir iki üç", 6) == "bir"
    assert clean_text("abcdefgh", 3) == "abc"


def test_normalize_category():
    assert normalize_category(["Ev", " ev ", "", "Mutfak &amp; Banyo"]) == "Ev > Mutfak & Banyo"
    assert normalize_category("Ev>Süpürge") == "Ev > Süpürge"
    assert normalize_category([]) == normalize_category(None) == ""


def test_select_reviews_orders_limits_and_dedupes():
    reviews = [
        Review(0, True, 9, "Yeni ama oy almamış bir yorum"),
        Review(5, True, 1, "En faydalı bulunan yorum metni"),
        Review(3, False, 2, "EN FAYDALI bulunan yorum metni"),  # yinelenen
        Review(9, True, 3, "kısa"),
        Review(1, True, 4, "Orta derecede faydalı yorum"),
    ]
    assert select_reviews(reviews, max_reviews=2) == [
        "En faydalı bulunan yorum metni", "Orta derecede faydalı yorum",
    ]


def test_unify_spellings_uses_most_common_variant():
    assert unify_spellings(["LG", "lg", "LG", "Bosch"]) == {"LG": "LG", "lg": "LG", "Bosch": "Bosch"}


def test_embedded_video_marker_removed():
    assert clean_text("Güzel [[VIDEOID:ab12]] ürün") == "Güzel ürün"
