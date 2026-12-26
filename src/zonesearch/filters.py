"""Parametrik filtreler: fiyat aralığı, kategori, marka, minimum puan, stok ve hariç tutma."""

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
    in_stock: bool | None = None
    exclude_brands: frozenset[str] = field(default_factory=frozenset)
    exclude_categories: frozenset[str] = field(default_factory=frozenset)

    @classmethod
    def create(
        cls,
        min_price: float | None = None,
        max_price: float | None = None,
        min_rating: float | None = None,
        categories: Iterable[str] | None = None,
        brands: Iterable[str] | None = None,
        in_stock: bool | None = None,
        exclude_brands: Iterable[str] | None = None,
        exclude_categories: Iterable[str] | None = None,
    ) -> Filters:
        if min_price is not None and max_price is not None and min_price > max_price:
            raise ValueError("min_price, max_price'tan büyük olamaz.")
        return cls(
            min_price=min_price,
            max_price=max_price,
            min_rating=min_rating,
            categories=_norm_set(categories),
            brands=_norm_set(brands),
            in_stock=in_stock,
            exclude_brands=_norm_set(exclude_brands),
            exclude_categories=_norm_set(exclude_categories),
        )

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
        if self.in_stock is True and (product.stock is None or product.stock <= 0):
            return False
        if self.in_stock is False and (product.stock is None or product.stock > 0):
            return False
        norm_brand = _NORM.normalize_value(product.brand)
        if self.brands and norm_brand not in self.brands:
            return False
        if self.exclude_brands and norm_brand in self.exclude_brands:
            return False
        if self.categories and not self._category_match(product.category, self.categories):
            return False
        if self.exclude_categories and self._category_match(
            product.category, self.exclude_categories
        ):
            return False
        return True

    def _category_match(self, category: str, target: frozenset[str] | None = None) -> bool:
        """'Elektronik > Kulaklık' hiyerarşisinde tam yol ya da herhangi bir seviye eşleşir."""
        wanted = self.categories if target is None else target
        segments = [_NORM.normalize_value(s) for s in category.split(">")]
        full = " ".join(s for s in segments if s)
        return any(c == full or c in segments for c in wanted)
