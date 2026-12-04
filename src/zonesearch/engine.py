"""SearchEngine: indeks + sorgu ayrıştırma + filtre + skorlama + sıralama birleşimi."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path

from zonesearch.filters import Filters
from zonesearch.index import ZoneIndex
from zonesearch.loader import load_products
from zonesearch.models import SearchResult
from zonesearch.query import parse_query
from zonesearch.scoring import ZoneScorer, ZoneWeights, get_scorer, weighted_zone_score
from zonesearch.text import Analyzer


class SearchEngine:
    def __init__(
        self,
        index: ZoneIndex,
        weights: ZoneWeights | None = None,
        scorer: ZoneScorer | str = "tfidf",
    ):
        self.index = index
        self.weights = weights or ZoneWeights()
        self.scorer = get_scorer(scorer) if isinstance(scorer, str) else scorer

    @classmethod
    def from_file(
        cls,
        path: str | Path,
        analyzer: Analyzer | None = None,
        field_map: Mapping[str, str] | None = None,
        **kwargs,
    ) -> SearchEngine:
        index = ZoneIndex(analyzer).add_all(load_products(path, field_map))
        return cls(index, **kwargs)

    def search(
        self,
        query: str,
        filters: Filters | None = None,
        weights: ZoneWeights | None = None,
        scorer: ZoneScorer | str | None = None,
        top_k: int | None = 10,
        parse: bool = True,
    ) -> list[SearchResult]:
        """Sorguyu çalıştırır.

        Akış: ayrıştır -> terimler -> aday dokümanlar (OR) -> parametrik filtre
              -> bölge skorları -> ağırlıklı toplam -> sırala.
        Açık `filters` argümanı, sorgu içindeki `anahtar:değer` filtrelerini ezer.
        Metin boşsa (yalnızca filtre), filtreye uyan ürünler puana göre listelenir.
        """
        weights = weights or self.weights
        if isinstance(scorer, str):
            scorer = get_scorer(scorer)
        scorer = scorer or self.scorer

        text, effective = query, Filters()
        if parse:
            parsed = parse_query(query)
            text, effective = parsed.text, parsed.filters
        if filters is not None:
            effective = effective.merge(filters)

        terms = self.index.analyzer(text)
        products = self.index.products
        doc_ids = self.index.candidates(terms) if terms else range(self.index.num_docs)
        doc_ids = [d for d in doc_ids if effective.matches(products[d])]

        zone_scores = scorer.zone_scores(self.index, terms, doc_ids)
        results = []
        for d in doc_ids:
            score = weighted_zone_score(zone_scores[d], weights)
            if terms and score <= 0:
                continue
            results.append(SearchResult(products[d], score, zone_scores[d]))

        results.sort(key=lambda r: (-r.score, -(r.product.rating or 0), r.product.id))
        return results[:top_k] if top_k else results
