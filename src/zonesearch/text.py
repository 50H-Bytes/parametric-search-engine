"""Metin ön-işleme: Türkçe'ye duyarlı küçük harfe çevirme, ASCII katlama, tokenizasyon."""

from __future__ import annotations

import re
from dataclasses import dataclass

from zonesearch.stemming import check_available, stem

# "sony'den" -> "sony" : kesme işaretinden sonraki eki at.
# Lookbehind, açılış tırnağını ek sanmamak için: "'sessiz' mod" -> sessiz, mod
_APOSTROPHE_SUFFIX_RE = re.compile(r"(?<=[^\W_])['’`][^\W_]+")
_TOKEN_RE = re.compile(r"[^\W_]+")
_TR_FOLD = str.maketrans("çğıöşüâîû", "cgiosuaiu")

# Bilinçli olarak küçük tutulmuş liste. Genişletmek bir deney konusudur (bkz. docs/EXPERIMENT_PLAN.md).
DEFAULT_STOPWORDS: frozenset[str] = frozenset(
    {
        # Türkçe
        "ve", "ile", "veya", "ya", "da", "de", "bir", "bu", "şu", "o", "için", "gibi", "çok",
        "daha", "en", "ama", "fakat", "ki", "mi", "mı", "mu", "mü", "ne", "her", "olarak",
        # İngilizce
        "the", "a", "an", "and", "or", "of", "for", "with", "to", "in", "on",
    }
)


def turkish_lower(text: str) -> str:
    """Türkçe kurallarına uygun lower(): 'I' -> 'ı', 'İ' -> 'i'."""
    return text.replace("I", "ı").replace("İ", "i").lower()


def fold_ascii(token: str) -> str:
    """Türkçe karakterleri ASCII karşılıklarına katlar: 'kulaklık' -> 'kulaklik'."""
    return token.translate(_TR_FOLD)


@dataclass(frozen=True)
class Analyzer:
    """Ham metni terimlere çeviren analiz zinciri.

    Parametreler:
        fold_ascii: Türkçe karakterleri katla (kullanıcı 'kulaklik' yazsa da eşleşsin).
        stopwords: Atılacak kelimeler (katlanmadan ÖNCE kontrol edilir).
        prefix_len: Verilirse her terim ilk N karaktere kesilir (Türkçe için basit "F5 stemming").
        stemmer: 'snowball-tr' ya da 'snowball-en' (bkz. stemming.py). prefix_len ile birlikte kullanılmaz.
        min_token_len: Bundan kısa terimler atılır.
    """

    fold_ascii: bool = True
    stopwords: frozenset[str] = DEFAULT_STOPWORDS
    prefix_len: int | None = None
    min_token_len: int = 1
    stemmer: str | None = None

    def __post_init__(self) -> None:
        if self.prefix_len is not None and self.prefix_len < 1:
            raise ValueError("prefix_len en az 1 olmalı.")
        if self.stemmer:
            if self.prefix_len:
                raise ValueError("prefix_len ve stemmer birlikte kullanılamaz; birini seçin.")
            check_available(self.stemmer)

    def __call__(self, text: str) -> list[str]:
        if not text:
            return []
        lowered = _APOSTROPHE_SUFFIX_RE.sub("", turkish_lower(text))
        out: list[str] = []
        for tok in _TOKEN_RE.findall(lowered):
            # İkinci kontrol: İngilizce "IN", Türkçe küçültmeyle "ın" olur.
            if tok in self.stopwords or tok.replace("ı", "i") in self.stopwords:
                continue
            # Türkçe gövdeleyici ı/ş/ğ gibi harflere ihtiyaç duyar, bu yüzden katlamadan önce çalışır.
            # İngilizce'de ise önce katlanır: "WASHING", Türkçe küçültmeyle "washıng" olmuştur.
            if self.stemmer == "snowball-tr":
                tok = stem(self.stemmer, tok)
            elif self.stemmer:
                tok = stem(self.stemmer, fold_ascii(tok))
            if self.fold_ascii:
                tok = fold_ascii(tok)
            if self.prefix_len:
                tok = tok[: self.prefix_len]
            if len(tok) < self.min_token_len:
                continue
            out.append(tok)
        return out

    def normalize_value(self, value: str) -> str:
        """Kategori/marka gibi parametrik değerleri karşılaştırma için normalize eder."""
        return " ".join(fold_ascii(t) for t in _TOKEN_RE.findall(turkish_lower(value)))
