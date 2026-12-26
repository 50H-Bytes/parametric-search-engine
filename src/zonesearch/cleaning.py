"""Ham katalog verisini temizleyen, kaynaktan bağımsız yardımcılar.

`scripts/prepare_*.py` betikleri bu fonksiyonları kullanır; böylece kurallar tek yerde durur ve
birim testiyle korunur.
"""

from __future__ import annotations

import html
import re
from collections import Counter, defaultdict
from collections.abc import Iterable
from dataclasses import dataclass

from zonesearch.text import fold_ascii, turkish_lower

_TAG_RE = re.compile(r"</?[a-zA-Z][^<>]*>")
_SPACE_RE = re.compile(r"\s+")
_EMBED_RE = re.compile(r"\[\[[A-Z]+:[^\]]*\]\]")  # Amazon yorumlarındaki [[VIDEOID:...]]


def comparison_key(text: str) -> str:
    """Büyük/küçük harf ve Türkçe karakter farkını yok sayan karşılaştırma anahtarı."""
    return fold_ascii(turkish_lower(text))


def clean_text(text: str | None, max_chars: int | None = None) -> str:
    """HTML varlıklarını çözer, etiketleri siler, boşlukları tekler; gerekirse kelime sınırında kısaltır."""
    if not text:
        return ""
    # Etiketler varlıklardan önce silinir; yoksa "&lt;5 kg&gt;" gibi gerçek metin etiket sanılır.
    s = _SPACE_RE.sub(" ", html.unescape(_TAG_RE.sub(" ", _EMBED_RE.sub(" ", text)))).strip()
    if max_chars is not None and len(s) > max_chars:
        head = s[: max_chars + 1]
        cut = head.rfind(" ")
        s = (head[:cut] if cut > 0 else s[:max_chars]).rstrip()
    return s


def normalize_category(levels: Iterable[str] | str | None) -> str:
    """Kategori yolunu 'Üst > Alt > Yaprak' biçimine getirir.

    Boş seviyeler ve art arda tekrarlanan seviyeler atılır ('A > a > B' -> 'A > B').
    """
    if not levels:
        return ""
    parts = levels.split(">") if isinstance(levels, str) else levels
    out: list[str] = []
    for part in parts:
        level = clean_text(part).replace(">", " ").strip()
        if level and (not out or comparison_key(level) != comparison_key(out[-1])):
            out.append(level)
    return " > ".join(out)


def unify_spellings(names: Iterable[str]) -> dict[str, str]:
    """Yalnızca yazımı farklı adları en sık kullanılan biçimde birleştirir.

    ['LG', 'lg', 'LG'] -> {'LG': 'LG', 'lg': 'LG'}
    """
    groups: dict[str, Counter[str]] = defaultdict(Counter)
    for name in names:
        groups[comparison_key(name)][name] += 1
    return {
        name: min(variants, key=lambda v: (-variants[v], v))
        for variants in groups.values()
        for name in variants
    }


@dataclass(frozen=True, order=True)
class Review:
    """Alan sırası aynı zamanda önem sırasıdır: önce faydalı oy, sonra doğrulanmış alım, sonra yenilik."""

    helpful_votes: int
    verified: bool
    timestamp: int
    text: str


def select_reviews(
    reviews: Iterable[Review], max_reviews: int = 20, max_chars: int = 500, min_chars: int = 15
) -> list[str]:
    """En faydalı yorumları seçer; çok kısa ve birebir aynı yorumları eler, uzunları kısaltır.

    Sınırlamanın amacı, binlerce yorumu olan ürünlerin review bölgesinde neredeyse her terimi
    içermesini ve böylece her sorguyla eşleşmesini önlemektir.
    """
    seen: set[str] = set()
    out: list[str] = []
    for review in sorted(reviews, reverse=True):
        if len(out) >= max_reviews:
            break
        text = clean_text(review.text, max_chars)
        key = comparison_key(text)
        if len(text) < min_chars or key in seen:
            continue
        seen.add(key)
        out.append(text)
    return out
