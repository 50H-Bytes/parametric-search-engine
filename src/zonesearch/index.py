"""Bölgesel (zone) ters indeks + yapılandırılmış alanlar için parametrik dizin.

Tasarım: her bölge için AYRI bir sözlük + posting listesi tutulur
(Manning et al., IR Kitabı, Şekil 6.2 yaklaşımı):

    _postings[Zone.TITLE]["kulaklik"] = {doc_id: tf, ...}
    _postings[Zone.BRAND]["sony"]     = {doc_id: tf, ...}

Ayrıca `self.parametric` (ParametricIndex), fiyat/puan için sıralı aralık dizini ve
marka/kategori/stok için ters harita sağlayarak parametrik filtreleri hızlandırır.
"""

from __future__ import annotations

import math
from collections import defaultdict
from collections.abc import Iterable, Mapping
from pathlib import Path

from zonesearch.models import Product, Zone
from zonesearch.parametric import ParametricIndex
from zonesearch.storage import load_index, save_index
from zonesearch.text import Analyzer

_EMPTY: Mapping[int, int] = {}


class ZoneIndex:
    def __init__(self, analyzer: Analyzer | None = None, zones: Iterable[Zone] = tuple(Zone)):
        self.analyzer = analyzer or Analyzer()
        self.zones: tuple[Zone, ...] = tuple(zones)
        self.products: list[Product] = []
        self._id_to_doc: dict[str, int] = {}
        self._postings: dict[Zone, dict[str, dict[int, int]]] = {
            z: defaultdict(dict) for z in self.zones
        }
        self._doc_len: dict[Zone, list[int]] = {z: [] for z in self.zones}
        # lnc ağırlıklandırması için doküman vektör normu: sqrt(sum((1+log tf)^2))
        self._doc_norm: dict[Zone, list[float]] = {z: [] for z in self.zones}
        # Tüm bölgeler birleşiminde bir terimin geçtiği benzersiz doküman sayısı (BM25F için)
        self._global_df: dict[str, int] = defaultdict(int)
        # Yapılandırılmış alanlar için parametrik dizin
        self.parametric = ParametricIndex(self.analyzer)

    # ------------------------------------------------------------------ yazma
    def add(self, product: Product) -> int:
        if product.id in self._id_to_doc:
            raise ValueError(f"Tekrarlanan ürün id: {product.id}")
        doc_id = len(self.products)
        self.products.append(product)
        self._id_to_doc[product.id] = doc_id

        doc_terms: set[str] = set()
        for zone in self.zones:
            terms = self.analyzer(product.zone_text(zone))
            tf: dict[str, int] = defaultdict(int)
            for t in terms:
                tf[t] += 1
            for t, c in tf.items():
                self._postings[zone][t][doc_id] = c
                doc_terms.add(t)
            self._doc_len[zone].append(len(terms))
            self._doc_norm[zone].append(
                math.sqrt(sum((1 + math.log10(c)) ** 2 for c in tf.values()))
            )

        for t in doc_terms:
            self._global_df[t] += 1

        self.parametric.add(doc_id, product)
        return doc_id

    def add_all(self, products: Iterable[Product]) -> ZoneIndex:
        for p in products:
            self.add(p)
        return self

    # ------------------------------------------------------------------ disk
    def save(self, path: str | Path) -> None:
        save_index(self, path)

    @classmethod
    def load(cls, path: str | Path) -> ZoneIndex:
        return load_index(path)

    # ------------------------------------------------------------------ okuma
    @property
    def num_docs(self) -> int:
        return len(self.products)

    def doc_id(self, product_id: str) -> int:
        return self._id_to_doc[product_id]

    def postings(self, zone: Zone, term: str) -> Mapping[int, int]:
        return self._postings[zone].get(term, _EMPTY)

    def df(self, zone: Zone, term: str) -> int:
        return len(self.postings(zone, term))

    def global_df(self, term: str) -> int:
        """Terimin herhangi bir bölgede geçtiği benzersiz doküman sayısı."""
        return self._global_df.get(term, 0)

    def idf(self, zone: Zone, term: str) -> float:
        df = self.df(zone, term)
        return math.log10(self.num_docs / df) if df else 0.0

    def bm25_idf(self, term: str, zone: Zone | None = None) -> float:
        """Negatif olmayan Robertson/Lucene BM25 IDF: ln((N - df + 0.5) / (df + 0.5) + 1)."""
        df = self.df(zone, term) if zone is not None else self.global_df(term)
        if df <= 0 or self.num_docs <= 0:
            return 0.0
        return math.log((self.num_docs - df + 0.5) / (df + 0.5) + 1.0)

    def doc_length(self, zone: Zone, doc_id: int) -> int:
        return self._doc_len[zone][doc_id]

    def avg_doc_length(self, zone: Zone) -> float:
        lens = self._doc_len[zone]
        return sum(lens) / len(lens) if lens else 0.0

    def doc_norm(self, zone: Zone, doc_id: int) -> float:
        return self._doc_norm[zone][doc_id]

    def vocabulary(self, zone: Zone) -> list[str]:
        return sorted(self._postings[zone])

    def candidates(self, terms: Iterable[str]) -> set[int]:
        """Herhangi bir bölgede herhangi bir sorgu terimini içeren dokümanlar (OR)."""
        out: set[int] = set()
        for t in set(terms):
            for zone in self.zones:
                out.update(self.postings(zone, t).keys())
        return out

    def stats(self) -> dict[str, object]:
        return {
            "num_docs": self.num_docs,
            "zones": {
                z.value: {
                    "vocabulary_size": len(self._postings[z]),
                    "avg_doc_length": round(self.avg_doc_length(z), 2),
                }
                for z in self.zones
            },
            "parametric": self.parametric.stats(),
        }
