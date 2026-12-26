"""Parametrik sorgu ayrıştırıcı.

Serbest metin ile `anahtar:değer` ve `-anahtar:değer` filtrelerini tek bir sorguda birleştirir::

    kablosuz kulaklık marka:sony -marka:jbl fiyat:1000-5000 puan:>=4 stok:var

Desteklenen anahtarlar (Türkçe / İngilizce):
    marka | brand       -> marka filtresi (birden fazla verilirse VEYA); `-marka:x` hariç tutar
    kategori | category -> kategori filtresi (birden fazla verilirse VEYA); `-kategori:x` hariç tutar
    fiyat | price       -> 100-500, 100..500, >100, >=100, <500, <=500, 100-, -500, 250
    puan | rating       -> 4, >=4, >4  (minimum puan)
    stok | stock        -> var/evet/true/1 (stokta), yok/hayir/false/0 (stokta yok)
Bilinmeyen anahtarlar serbest metin olarak bırakılır.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from zonesearch.filters import Filters

_FIELD_RE = re.compile(
    r'(?<!\S)(?P<neg>-?)(?P<key>[^\W\d_]+):(?:"(?P<quoted>[^"]*)"|(?P<value>\S+))'
)

_KEY_ALIASES = {
    "marka": "brand",
    "brand": "brand",
    "kategori": "category",
    "category": "category",
    "fiyat": "price",
    "price": "price",
    "puan": "rating",
    "rating": "rating",
    "stok": "stock",
    "stock": "stock",
}

_STOCK_TRUE = {"var", "evet", "true", "1", "yes", "in"}
_STOCK_FALSE = {"yok", "hayir", "hayır", "false", "0", "no", "out"}


@dataclass(frozen=True)
class ParsedQuery:
    text: str
    filters: Filters


def _num(s: str) -> float:
    return float(s.strip().replace(",", "."))


def _parse_stock(value: str) -> bool:
    v = value.strip().lower()
    if v in _STOCK_TRUE:
        return True
    if v in _STOCK_FALSE:
        return False
    raise ValueError(f"Geçersiz stok değeri: {value!r}")


def parse_range(value: str) -> tuple[float | None, float | None]:
    """'100-500' -> (100, 500), '>=100' -> (100, None), '<500' -> (None, 500), '250' -> (250, 250)."""
    v = value.strip()
    if v.startswith((">=", "<=")):
        n = _num(v[2:])
        return (n, None) if v[0] == ">" else (None, n)
    if v.startswith((">", "<")):
        n = _num(v[1:])
        return (n, None) if v[0] == ">" else (None, n)
    for sep in ("..", "-"):
        if sep in v:
            lo, hi = v.split(sep, 1)
            return (_num(lo) if lo else None, _num(hi) if hi else None)
    n = _num(v)
    return n, n


def parse_query(query: str) -> ParsedQuery:
    brands: list[str] = []
    exclude_brands: list[str] = []
    categories: list[str] = []
    exclude_categories: list[str] = []
    min_price = max_price = min_rating = None
    in_stock: bool | None = None
    leftovers: list[str] = []
    pos = 0

    for m in _FIELD_RE.finditer(query):
        key = _KEY_ALIASES.get(m.group("key").lower())
        negated = bool(m.group("neg"))
        value = m.group("quoted") if m.group("quoted") is not None else m.group("value")
        if key is None:
            continue  # serbest metin olarak kalsın
        leftovers.append(query[pos : m.start()])
        pos = m.end()
        try:
            if key == "brand":
                (exclude_brands if negated else brands).append(value)
            elif key == "category":
                (exclude_categories if negated else categories).append(value)
            elif key == "stock":
                parsed_stock = _parse_stock(value)
                in_stock = (not parsed_stock) if negated else parsed_stock
            elif key == "price":
                if negated:
                    raise ValueError("Fiyat filtresinde '-' öneki desteklenmez.")
                min_price, max_price = parse_range(value)
            elif key == "rating":
                if negated:
                    raise ValueError("Puan filtresinde '-' öneki desteklenmez.")
                min_rating = parse_range(value)[0]
        except ValueError as e:
            raise ValueError(f"Geçersiz filtre değeri: {m.group(0)!r}") from e
    leftovers.append(query[pos:])

    text = " ".join(" ".join(leftovers).split())
    filters = Filters.create(
        min_price=min_price,
        max_price=max_price,
        min_rating=min_rating,
        categories=categories,
        brands=brands,
        in_stock=in_stock,
        exclude_brands=exclude_brands,
        exclude_categories=exclude_categories,
    )
    return ParsedQuery(text=text, filters=filters)
