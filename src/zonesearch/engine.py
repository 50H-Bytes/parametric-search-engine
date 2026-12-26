"""SearchEngine: bölgesel indeks + parametrik dizin + sorgu ayrıştırma + skorlama + sıralama."""

from __future__ import annotations

import math
import time
from collections.abc import Mapping
from pathlib import Path

from zonesearch.filters import Filters
from zonesearch.index import ZoneIndex
from zonesearch.loader import load_products
from zonesearch.models import SearchResponse, SearchResult, Zone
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
        self.last_latency_ms: float = 0.0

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

    @classmethod
    def from_index(cls, path: str | Path, **kwargs) -> SearchEngine:
        """`ZoneIndex.save` ile kaydedilmiş indeksi yükler; metin yeniden analiz edilmez."""
        return cls(ZoneIndex.load(path), **kwargs)

    def search_with_stats(
        self,
        query: str,
        filters: Filters | None = None,
        weights: ZoneWeights | None = None,
        scorer: ZoneScorer | str | None = None,
        top_k: int | None = 10,
        parse: bool = True,
    ) -> SearchResponse:
        """Sorguyu çalıştırır ve sonuçlarla birlikte gecikme (ms) ve aday istatistiklerini döndürür."""
        t0 = time.perf_counter()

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

        if terms:
            candidates = self.index.candidates(terms)
            total_candidates = len(candidates)
            filtered_ids = self.index.parametric.filter_doc_ids(effective, candidates)
        else:
            total_candidates = self.index.num_docs
            filtered_ids = self.index.parametric.filter_doc_ids(effective, None)

        doc_ids = sorted(filtered_ids)
        results: list[SearchResult] = []

        if hasattr(scorer, "score_documents"):
            scored_map = scorer.score_documents(self.index, terms, doc_ids, weights)
            for d in doc_ids:
                score, zone_scores = scored_map[d]
                if terms and score <= 0:
                    continue
                results.append(SearchResult(products[d], score, zone_scores))
        else:
            zone_scores_map = scorer.zone_scores(self.index, terms, doc_ids)
            for d in doc_ids:
                score = weighted_zone_score(zone_scores_map[d], weights)
                if terms and score <= 0:
                    continue
                results.append(SearchResult(products[d], score, zone_scores_map[d]))

        results.sort(
            key=lambda r: (
                -r.score,
                -(r.product.rating or 0.0),
                -math.log1p(r.product.rating_count),
                r.product.id,
            )
        )
        sliced = results[:top_k] if top_k else results
        latency_ms = (time.perf_counter() - t0) * 1000.0
        self.last_latency_ms = latency_ms

        norm_w = weights.normalized()
        return SearchResponse(
            results=sliced,
            latency_ms=latency_ms,
            total_candidates=total_candidates,
            filtered_count=len(doc_ids),
            query_terms=tuple(terms),
            scorer_name=scorer.name,
            normalized_weights={z: norm_w.get(z) for z in Zone},
        )

    def search(
        self,
        query: str,
        filters: Filters | None = None,
        weights: ZoneWeights | None = None,
        scorer: ZoneScorer | str | None = None,
        top_k: int | None = 10,
        parse: bool = True,
    ) -> list[SearchResult]:
        """Sorguyu çalıştırır ve sıralı `SearchResult` listesini döndürür.

        Akış: ayrıştır -> terimler -> aday dokümanlar (OR) -> parametrik dizin filtresi
              -> bölge skorları / BM25F -> ağırlıklı toplam -> sırala.
        Açık `filters` argümanı, sorgu içindeki `anahtar:değer` filtrelerini ezer.
        Metin boşsa (yalnızca filtre), filtreye uyan ürünler puana göre listelenir.
        """
        return self.search_with_stats(
            query=query,
            filters=filters,
            weights=weights,
            scorer=scorer,
            top_k=top_k,
            parse=parse,
        ).results
