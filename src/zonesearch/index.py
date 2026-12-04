"""Bölgesel (zone) ters indeks.

Tasarım: her bölge için AYRI bir sözlük + posting listesi tutulur
(Manning et al., IR Kitabı, Şekil 6.2 yaklaşımı):

    _postings[Zone.TITLE]["kulaklik"] = {doc_id: tf, ...}
    _postings[Zone.BRAND]["sony"]     = {doc_id: tf, ...}

Alternatif (Şekil 6.3): bölgeyi posting içine kodlamak (term -> [(doc, {zones})]).
Ayrı sözlükler bölge-başına df/idf hesaplamayı ve bölge eklemeyi kolaylaştırdığı için seçildi.
"""

from __future__ import annotations

import math
from collections import defaultdict
from collections.abc import Iterable, Mapping

from zonesearch.models import Product, Zone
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

    # ------------------------------------------------------------------ yazma
    def add(self, product: Product) -> int:
        if product.id in self._id_to_doc:
            raise ValueError(f"Tekrarlanan ürün id: {product.id}")
        doc_id = len(self.products)
        self.products.append(product)
        self._id_to_doc[product.id] = doc_id

        for zone in self.zones:
            terms = self.analyzer(product.zone_text(zone))
            tf: dict[str, int] = defaultdict(int)
            for t in terms:
                tf[t] += 1
            for t, c in tf.items():
                self._postings[zone][t][doc_id] = c
            self._doc_len[zone].append(len(terms))
            self._doc_norm[zone].append(
                math.sqrt(sum((1 + math.log10(c)) ** 2 for c in tf.values()))
            )
        return doc_id

    def add_all(self, products: Iterable[Product]) -> ZoneIndex:
        for p in products:
            self.add(p)
        return self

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

    def idf(self, zone: Zone, term: str) -> float:
        df = self.df(zone, term)
        return math.log10(self.num_docs / df) if df else 0.0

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
        }
