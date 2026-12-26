"""zonesearch — çok alanlı (zone / parametric) e-ticaret ürün arama motoru.

Hızlı kullanım::

    from zonesearch import SearchEngine, ZoneWeights

    engine = SearchEngine.from_file("data/sample/products.json")
    for r in engine.search("kablosuz kulaklık fiyat:<5000", scorer="bm25f", top_k=5):
        print(r.score, r.product.title)
"""

from zonesearch.engine import SearchEngine
from zonesearch.filters import Filters
from zonesearch.index import ZoneIndex
from zonesearch.loader import load_products
from zonesearch.models import Product, SearchResponse, SearchResult, Zone
from zonesearch.parametric import ParametricIndex
from zonesearch.query import ParsedQuery, parse_query
from zonesearch.scoring import (
    BM25FScorer,
    BM25ZoneScorer,
    BooleanZoneScorer,
    TfIdfZoneScorer,
    ZoneWeights,
    get_scorer,
)
from zonesearch.text import Analyzer

__all__ = [
    "Analyzer",
    "BM25FScorer",
    "BM25ZoneScorer",
    "BooleanZoneScorer",
    "Filters",
    "ParametricIndex",
    "ParsedQuery",
    "Product",
    "SearchEngine",
    "SearchResponse",
    "SearchResult",
    "TfIdfZoneScorer",
    "Zone",
    "ZoneIndex",
    "ZoneWeights",
    "get_scorer",
    "load_products",
    "parse_query",
]

__version__ = "0.1.0"
