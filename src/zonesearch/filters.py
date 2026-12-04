"""Parametrik filtreler: fiyat aralığı, kategori, marka, minimum puan."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field, replace

from zonesearch.models import Product
from zonesearch.text import Analyzer

_NORM = Analyzer()


def _norm_set(values: Iterable[str] | None) -> frozenset[str]:
    return frozenset(_NORM.normalize_value(v) for v in (values or ()) if v and v.strip())


@dataclass(frozen=True)
class Filters:
    min_price: float | None = None
    max_price: float | None = None
    min_rating: float | None = None
    categories: frozenset[str] = field(default_factory=frozenset)
    brands: frozenset[str] = field(default_factory=frozenset)

    @classmethod
    def create(
        cls,
        min_price: float | None = None,
        max_price: float | None = None,
        min_rating: float | None = None,
        categories: Iterable[str] | None = None,
        brands: Iterable[str] | None = None,
    ) -> Filters:
        if min_price is not None and max_price is not None and min_price > max_price:
            raise ValueError("min_price, max_price'tan büyük olamaz.")
        return cls(min_price, max_price, min_rating, _norm_set(categories), _norm_set(brands))

    def is_empty(self) -> bool:
        return self == Filters()

    def merge(self, override: Filters) -> Filters:
        """`override` içindeki dolu alanlar bu filtrenin üzerine yazılır."""
        changes = {
            k: v
            for k, v in vars(override).items()
            if v is not None and v != frozenset()
        }
        return replace(self, **changes)

    def matches(self, product: Product) -> bool:
        if self.min_price is not None and (product.price is None or product.price < self.min_price):
            return False
        if self.max_price is not None and (product.price is None or product.price > self.max_price):
            return False
        if self.min_rating is not None and (
            product.rating is None or product.rating < self.min_rating
        ):
            return False
        if self.brands and _NORM.normalize_value(product.brand) not in self.brands:
            return False
        if self.categories and not self._category_match(product.category):
            return False
        return True

    def _category_match(self, category: str) -> bool:
        """'Elektronik > Kulaklık' hiyerarşisinde tam yol ya da herhangi bir seviye eşleşir."""
        segments = [_NORM.normalize_value(s) for s in category.split(">")]
        full = " ".join(s for s in segments if s)
        return any(c == full or c in segments for c in self.categories)
