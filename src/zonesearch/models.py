"""Temel veri modelleri: Zone (bölge), Product (ürün), SearchResult (sonuç)."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class Zone(str, Enum):
    """İndekslenen serbest-metin bölgeleri.

    Parametrik alanlar (fiyat, puan, kategori) bölge DEĞİLDİR; bunlar filtrelemede kullanılır.
    """

    TITLE = "title"
    BRAND = "brand"
    DESCRIPTION = "description"
    REVIEW = "review"


@dataclass
class Product:
    """Kanonik ürün şeması. Kaynak veri `loader.py` ile bu şemaya dönüştürülür."""

    id: str
    title: str
    brand: str = ""
    category: str = ""
    price: float | None = None
    rating: float | None = None
    rating_count: int = 0
    stock: int | None = None
    description: str = ""
    specs: dict[str, str] = field(default_factory=dict)
    reviews: list[str] = field(default_factory=list)
    extra: dict[str, Any] = field(default_factory=dict)

    @property
    def in_stock(self) -> bool | None:
        """Stok durumunu döndürür (bilinmiyorsa None)."""
        return None if self.stock is None else self.stock > 0

    def zone_text(self, zone: Zone) -> str:
        """Bir bölgenin indekslenecek ham metnini döndürür.

        Teknik özellikler (specs) DESCRIPTION bölgesine katılır; böylece proje tanımındaki
        4 ağırlık (Title/Brand/Description/Review) korunur.
        """
        if zone is Zone.TITLE:
            return self.title
        if zone is Zone.BRAND:
            return self.brand
        if zone is Zone.DESCRIPTION:
            spec_text = " ".join(f"{k} {v}" for k, v in self.specs.items())
            return f"{self.description} {spec_text}".strip()
        if zone is Zone.REVIEW:
            return " ".join(self.reviews)
        raise ValueError(f"Bilinmeyen bölge: {zone!r}")


@dataclass(frozen=True)
class SearchResult:
    product: Product
    score: float
    zone_scores: dict[Zone, float]


@dataclass(frozen=True)
class SearchResponse:
    """Sorgu sonuçlarıyla birlikte gecikme ve aday istatistiklerini taşır."""

    results: list[SearchResult]
    latency_ms: float
    total_candidates: int
    filtered_count: int
    query_terms: tuple[str, ...]
    scorer_name: str
    normalized_weights: dict[Zone, float]
