"""Weighted Zone Scoring.

    score(q, d) = Σ_i  g_i · s_i(q, d)        ,  Σ_i g_i = 1

g_i : bölge ağırlığı (varsayılan Title=0.4, Brand=0.3, Description=0.2, Review=0.1)
s_i : sorgunun i. bölgedeki eşleşme skoru, [0, 1] aralığında.

s_i'yi hesaplayan iki skorlayıcı hazırdır:
  * BooleanZoneScorer : ders kitabındaki klasik tanım (eşleşme var/yok, ya da eşleşen terim oranı)
  * TfIdfZoneScorer   : bölge içinde lnc.ltc kosinüs benzerliği

Yeni bir skorlayıcı (ör. BM25F) eklemek için `ZoneScorer` protokolünü uygulayıp `SCORERS`'a kaydedin.
"""

from __future__ import annotations

import math
from collections import Counter
from collections.abc import Iterable, Mapping
from dataclasses import asdict, dataclass
from typing import Protocol

from zonesearch.index import ZoneIndex
from zonesearch.models import Zone


@dataclass(frozen=True)
class ZoneWeights:
    title: float = 0.4
    brand: float = 0.3
    description: float = 0.2
    review: float = 0.1

    def __post_init__(self) -> None:
        values = self.as_dict().values()
        if any(v < 0 for v in values):
            raise ValueError("Bölge ağırlıkları negatif olamaz.")
        if sum(values) <= 0:
            raise ValueError("Bölge ağırlıklarının toplamı > 0 olmalı.")

    def get(self, zone: Zone) -> float:
        return getattr(self, zone.value)

    def as_dict(self) -> dict[str, float]:
        return asdict(self)

    def normalized(self) -> ZoneWeights:
        total = sum(self.as_dict().values())
        return ZoneWeights(**{k: v / total for k, v in self.as_dict().items()})

    @classmethod
    def from_dict(cls, data: Mapping[str, float]) -> ZoneWeights:
        unknown = set(data) - {z.value for z in Zone}
        if unknown:
            raise ValueError(f"Bilinmeyen bölge(ler): {sorted(unknown)}")
        return cls(**{z.value: float(data.get(z.value, 0.0)) for z in Zone})

    @classmethod
    def from_string(cls, text: str) -> ZoneWeights:
        """'0.4,0.3,0.2,0.1' (title,brand,description,review sırası) formatını okur."""
        parts = [float(p) for p in text.split(",")]
        if len(parts) != len(Zone):
            raise ValueError("4 ağırlık gerekli: title,brand,description,review")
        return cls(*parts)

    def __str__(self) -> str:
        return ",".join(f"{v:g}" for v in self.as_dict().values())


ZoneScoreMap = dict[int, dict[Zone, float]]


class ZoneScorer(Protocol):
    name: str

    def zone_scores(
        self, index: ZoneIndex, terms: list[str], doc_ids: Iterable[int]
    ) -> ZoneScoreMap: ...


def weighted_zone_score(zone_scores: Mapping[Zone, float], weights: ZoneWeights) -> float:
    w = weights.normalized()
    return sum(w.get(z) * s for z, s in zone_scores.items())


class BooleanZoneScorer:
    """s_i ∈ {0,1} (mode='all') ya da eşleşen benzersiz terim oranı (mode='fraction')."""

    def __init__(self, mode: str = "fraction"):
        if mode not in {"fraction", "all", "any"}:
            raise ValueError("mode: 'fraction' | 'all' | 'any'")
        self.mode = mode
        self.name = f"boolean-{mode}"

    def zone_scores(self, index: ZoneIndex, terms: list[str], doc_ids: Iterable[int]) -> ZoneScoreMap:
        unique = list(dict.fromkeys(terms))
        out: ZoneScoreMap = {}
        for d in doc_ids:
            scores: dict[Zone, float] = {}
            for zone in index.zones:
                if not unique:
                    scores[zone] = 0.0
                    continue
                matched = sum(1 for t in unique if d in index.postings(zone, t))
                if self.mode == "fraction":
                    scores[zone] = matched / len(unique)
                elif self.mode == "all":
                    scores[zone] = 1.0 if matched == len(unique) else 0.0
                else:  # any
                    scores[zone] = 1.0 if matched else 0.0
            out[d] = scores
        return out


class TfIdfZoneScorer:
    """Her bölge içinde SMART lnc.ltc kosinüs benzerliği (Manning 6.4).

    doküman: (1 + log tf), idf yok, kosinüs normalizasyonu
    sorgu  : (1 + log tf) · idf_zone(t), kosinüs normalizasyonu
    """

    name = "tfidf"

    def zone_scores(self, index: ZoneIndex, terms: list[str], doc_ids: Iterable[int]) -> ZoneScoreMap:
        q_tf = Counter(terms)
        q_vecs: dict[Zone, dict[str, float]] = {}
        for zone in index.zones:
            vec = {
                t: (1 + math.log10(c)) * index.idf(zone, t)
                for t, c in q_tf.items()
                if index.idf(zone, t) > 0
            }
            norm = math.sqrt(sum(w * w for w in vec.values()))
            q_vecs[zone] = {t: w / norm for t, w in vec.items()} if norm else {}

        out: ZoneScoreMap = {}
        for d in doc_ids:
            scores: dict[Zone, float] = {}
            for zone in index.zones:
                d_norm = index.doc_norm(zone, d)
                if not d_norm or not q_vecs[zone]:
                    scores[zone] = 0.0
                    continue
                dot = 0.0
                for t, qw in q_vecs[zone].items():
                    tf = index.postings(zone, t).get(d)
                    if tf:
                        dot += qw * (1 + math.log10(tf)) / d_norm
                scores[zone] = dot
            out[d] = scores
        return out


SCORERS = {
    "boolean": lambda: BooleanZoneScorer("fraction"),
    "boolean-all": lambda: BooleanZoneScorer("all"),
    "boolean-any": lambda: BooleanZoneScorer("any"),
    "tfidf": TfIdfZoneScorer,
}


def get_scorer(name: str) -> ZoneScorer:
    try:
        return SCORERS[name]()
    except KeyError:
        raise ValueError(f"Bilinmeyen skorlayıcı '{name}'. Seçenekler: {sorted(SCORERS)}") from None
