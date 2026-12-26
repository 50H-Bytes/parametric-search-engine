"""Yapılandırılmış alanlar için parametrik dizin (Parametric Index).

Fiyat ve puan gibi sayısal alanlarda sıralı liste + ikili arama (`bisect`) ile O(log N + K)
aralık sorgusu; marka, kategori (hiyerarşik) ve stok alanlarında ters harita (inverted map)
kullanarak hızlı küme kesişimi sağlar.
"""

from __future__ import annotations

from bisect import bisect_left, bisect_right
from collections import defaultdict
from collections.abc import Iterable

from zonesearch.filters import Filters
from zonesearch.models import Product
from zonesearch.text import Analyzer


class ParametricIndex:
    """Yapılandırılmış ürün öznitelikleri için bellek-içi parametrik dizin."""

    def __init__(self, analyzer: Analyzer | None = None):
        self.analyzer = analyzer or Analyzer()
        self._num_docs: int = 0
        self._by_brand: dict[str, set[int]] = defaultdict(set)
        self._by_category: dict[str, set[int]] = defaultdict(set)
        self._in_stock: set[int] = set()
        self._out_of_stock: set[int] = set()

        # Sayısal alanlar için (değer, doc_id) çiftleri; sorgu öncesi tembel sıralanır.
        self._prices: list[tuple[float, int]] = []
        self._price_keys: list[float] = []
        self._prices_dirty: bool = False

        self._ratings: list[tuple[float, int]] = []
        self._rating_keys: list[float] = []
        self._ratings_dirty: bool = False

    def add(self, doc_id: int, product: Product) -> None:
        """Ürünün yapılandırılmış alanlarını parametrik dizinlere ekler."""
        self._num_docs = max(self._num_docs, doc_id + 1)

        if product.brand:
            brand_key = self.analyzer.normalize_value(product.brand)
            if brand_key:
                self._by_brand[brand_key].add(doc_id)

        if product.category:
            segments = [self.analyzer.normalize_value(s) for s in product.category.split(">")]
            segments = [s for s in segments if s]
            for seg in segments:
                self._by_category[seg].add(doc_id)
            if segments:
                full = " ".join(segments)
                self._by_category[full].add(doc_id)

        if product.stock is not None:
            if product.stock > 0:
                self._in_stock.add(doc_id)
            else:
                self._out_of_stock.add(doc_id)

        if product.price is not None:
            self._prices.append((product.price, doc_id))
            self._prices_dirty = True

        if product.rating is not None:
            self._ratings.append((product.rating, doc_id))
            self._ratings_dirty = True

    def _ensure_prices_sorted(self) -> None:
        if self._prices_dirty:
            self._prices.sort(key=lambda pair: pair[0])
            self._price_keys = [p for p, _ in self._prices]
            self._prices_dirty = False

    def _ensure_ratings_sorted(self) -> None:
        if self._ratings_dirty:
            self._ratings.sort(key=lambda pair: pair[0])
            self._rating_keys = [r for r, _ in self._ratings]
            self._ratings_dirty = False

    def price_range(self, min_price: float | None = None, max_price: float | None = None) -> set[int]:
        """[min_price, max_price] aralığındaki dokümanları O(log N + K) ile döndürür."""
        self._ensure_prices_sorted()
        lo = bisect_left(self._price_keys, min_price) if min_price is not None else 0
        hi = bisect_right(self._price_keys, max_price) if max_price is not None else len(self._prices)
        return {doc_id for _, doc_id in self._prices[lo:hi]}

    def min_rating_docs(self, min_rating: float) -> set[int]:
        """rating >= min_rating koşulunu sağlayan dokümanları O(log N + K) ile döndürür."""
        self._ensure_ratings_sorted()
        lo = bisect_left(self._rating_keys, min_rating)
        return {doc_id for _, doc_id in self._ratings[lo:]}

    def by_brands(self, brands: Iterable[str]) -> set[int]:
        """Verilen normalize edilmiş markalardan herhangi birine uyan dokümanlar (VEYA)."""
        out: set[int] = set()
        for b in brands:
            out.update(self._by_brand.get(b, ()))
        return out

    def by_categories(self, categories: Iterable[str]) -> set[int]:
        """Verilen normalize edilmiş kategorilerden herhangi birine uyan dokümanlar (VEYA)."""
        out: set[int] = set()
        for c in categories:
            out.update(self._by_category.get(c, ()))
        return out

    def by_stock(self, in_stock: bool) -> set[int]:
        """Stok durumuna göre doküman kümesini döndürür."""
        return set(self._in_stock if in_stock else self._out_of_stock)

    def filter_doc_ids(
        self, filters: Filters, candidates: set[int] | None = None
    ) -> set[int]:
        """Parametrik filtreleri dizin kesişimleriyle uygular.

        `candidates` verilirse yalnızca bu aday kümesi üzerinden daraltma yapılır;
        verilmezse tüm indekslenmiş dokümanlar temel alınır.
        """
        result: set[int] = (
            set(candidates) if candidates is not None else set(range(self._num_docs))
        )
        if filters.is_empty() or not result:
            return result

        if filters.in_stock is not None:
            result &= self._in_stock if filters.in_stock else self._out_of_stock
            if not result:
                return result

        if filters.brands:
            result &= self.by_brands(filters.brands)
            if not result:
                return result

        if filters.categories:
            result &= self.by_categories(filters.categories)
            if not result:
                return result

        if filters.min_price is not None or filters.max_price is not None:
            result &= self.price_range(filters.min_price, filters.max_price)
            if not result:
                return result

        if filters.min_rating is not None:
            result &= self.min_rating_docs(filters.min_rating)
            if not result:
                return result

        if filters.exclude_brands:
            result -= self.by_brands(filters.exclude_brands)
            if not result:
                return result

        if filters.exclude_categories:
            result -= self.by_categories(filters.exclude_categories)

        return result

    def stats(self) -> dict[str, object]:
        """Parametrik dizin istatistiklerini döndürür."""
        self._ensure_prices_sorted()
        self._ensure_ratings_sorted()
        return {
            "unique_brands": len(self._by_brand),
            "indexed_category_keys": len(self._by_category),
            "price_range": (
                [self._price_keys[0], self._price_keys[-1]] if self._price_keys else None
            ),
            "rating_range": (
                [self._rating_keys[0], self._rating_keys[-1]] if self._rating_keys else None
            ),
            "in_stock_count": len(self._in_stock),
            "out_of_stock_count": len(self._out_of_stock),
        }
