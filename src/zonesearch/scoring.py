"""Weighted Zone Scoring & BM25F.

    score(q, d) = Σ_i  g_i · s_i(q, d)        ,  Σ_i g_i = 1

g_i : bölge ağırlığı (varsayılan Title=0.4, Brand=0.3, Description=0.2, Review=0.1)
s_i : sorgunun i. bölgedeki eşleşme skoru, [0, 1] aralığında.

Hazır skorlayıcılar:
  * BooleanZoneScorer : ders kitabındaki klasik tanım (eşleşme var/yok ya da terim oranı)
  * TfIdfZoneScorer   : bölge içinde SMART lnc.ltc kosinüs benzerliği
  * BM25ZoneScorer    : her bölge için bağımsız Okapi BM25 puanlaması
  * BM25FScorer       : Robertson et al. (CIKM 2004) çok alanlı BM25F — bölge ağırlıkları
                        doygunluk (k1) fonksiyonunun içine girer, bölge-bazlı uzunluk
                        normalizasyonu (b_z) uygulanır.
"""

from __future__ import annotations

import math
from collections import Counter
from collections.abc import Iterable, Mapping
from dataclasses import asdict, dataclass
from typing import Protocol

from zonesearch.index import ZoneIndex
from zonesearch.models import Zone

DEFAULT_BM25F_B: dict[Zone, float] = {
    Zone.TITLE: 0.75,
    Zone.BRAND: 0.25,
    Zone.DESCRIPTION: 0.75,
    Zone.REVIEW: 0.85,
}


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

    def zone_scores(
        self, index: ZoneIndex, terms: list[str], doc_ids: Iterable[int]
    ) -> ZoneScoreMap:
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

    def zone_scores(
        self, index: ZoneIndex, terms: list[str], doc_ids: Iterable[int]
    ) -> ZoneScoreMap:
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


class BM25ZoneScorer:
    """Her bölge içinde bağımsız Okapi BM25 skorlayıcısı.

    `normalize=True` iken her bölge skoru, sorgunun teorik üst sınırı olan
    `Σ_t q_tf(t) · IDF_z(t) · (k1 + 1)` ile bölünerek [0, 1] aralığına ölçeklenir;
    bu işlem sorgu içi sıralamayı değiştirmeden `weighted_zone_score` ile tam uyum sağlar.
    """

    name = "bm25"

    def __init__(self, k1: float = 1.2, b: float = 0.75, normalize: bool = True):
        if k1 < 0:
            raise ValueError("k1 negatif olamaz.")
        if not 0.0 <= b <= 1.0:
            raise ValueError("b değeri [0, 1] aralığında olmalı.")
        self.k1 = k1
        self.b = b
        self.normalize = normalize

    def zone_scores(
        self, index: ZoneIndex, terms: list[str], doc_ids: Iterable[int]
    ) -> ZoneScoreMap:
        q_tf = Counter(terms)
        zone_idf: dict[Zone, dict[str, float]] = {}
        zone_max: dict[Zone, float] = {}
        avg_lens: dict[Zone, float] = {}

        for zone in index.zones:
            avg_lens[zone] = index.avg_doc_length(zone)
            idfs = {t: index.bm25_idf(t, zone) for t in q_tf if index.df(zone, t) > 0}
            zone_idf[zone] = idfs
            zone_max[zone] = sum(q_tf[t] * idf * (self.k1 + 1.0) for t, idf in idfs.items())

        out: ZoneScoreMap = {}
        for d in doc_ids:
            scores: dict[Zone, float] = {}
            for zone in index.zones:
                idfs = zone_idf[zone]
                avgdl = avg_lens[zone]
                if not idfs or avgdl <= 0:
                    scores[zone] = 0.0
                    continue
                dl = index.doc_length(zone, d)
                norm_factor = self.k1 * (1.0 - self.b + self.b * (dl / avgdl))
                raw = 0.0
                for t, idf in idfs.items():
                    tf = index.postings(zone, t).get(d)
                    if tf:
                        raw += q_tf[t] * idf * (tf * (self.k1 + 1.0)) / (tf + norm_factor)
                if self.normalize and zone_max[zone] > 0:
                    scores[zone] = raw / zone_max[zone]
                else:
                    scores[zone] = raw
            out[d] = scores
        return out


class BM25FScorer:
    """Çok alanlı Okapi BM25F skorlayıcısı (Robertson, Zaragoza & Taylor, CIKM 2004).

    Bölge skorlarını ayrı ayrı toplayan doğrusal ağırlıklandırmadan farklı olarak,
    her bölgenin uzunluk-normalize edilmiş terim frekanslarını bölge ağırlığıyla
    birleştirip tek bir doygunluk (k1) fonksiyonundan geçirir:

        pseudo_tf(t, d) = Σ_z w_z · tf_{z,t,d} / ((1 - b_z) + b_z · (|d|_z / avgdl_z))
        BM25F(q, d)     = Σ_t q_tf(t) · IDF_global(t) · (pseudo_tf · (k1 + 1)) / (k1 + pseudo_tf)

    Açıklanabilirlik (explainability) için her terimin skoru, bölgelerin `pseudo_tf`
    katkısına orantılı olarak `zone_scores` sözlüğüne dağıtılır (Σ_z contrib_z == score).
    """

    name = "bm25f"

    def __init__(
        self,
        k1: float = 1.2,
        b_per_zone: Mapping[Zone, float] | None = None,
        normalize: bool = True,
    ):
        if k1 < 0:
            raise ValueError("k1 negatif olamaz.")
        b_map = dict(DEFAULT_BM25F_B)
        if b_per_zone:
            for z, b_val in b_per_zone.items():
                if not 0.0 <= b_val <= 1.0:
                    raise ValueError(f"{z.value} için b değeri [0, 1] aralığında olmalı.")
                b_map[z] = b_val
        self.k1 = k1
        self.b_per_zone = b_map
        self.normalize = normalize

    def score_documents(
        self,
        index: ZoneIndex,
        terms: list[str],
        doc_ids: Iterable[int],
        weights: ZoneWeights,
    ) -> dict[int, tuple[float, dict[Zone, float]]]:
        """Gerçek BM25F toplam skorunu ve bölge bazlı orantılı katkıları döndürür."""
        q_tf = Counter(terms)
        global_idfs = {t: index.bm25_idf(t) for t in q_tf if index.global_df(t) > 0}
        max_possible = sum(q_tf[t] * idf * (self.k1 + 1.0) for t, idf in global_idfs.items())

        norm_w = weights.normalized()
        # Eşit ağırlık durumunda her bölge ağırlığının 1.0 olması için |Z| ile ölçekle
        zone_boosts = {z: norm_w.get(z) * len(index.zones) for z in index.zones}
        avg_lens = {z: index.avg_doc_length(z) for z in index.zones}

        out: dict[int, tuple[float, dict[Zone, float]]] = {}
        for d in doc_ids:
            contribs: dict[Zone, float] = {z: 0.0 for z in index.zones}
            total = 0.0
            if global_idfs:
                for t, idf in global_idfs.items():
                    zone_tfs: dict[Zone, float] = {}
                    pseudo_tf = 0.0
                    for z in index.zones:
                        w_z = zone_boosts[z]
                        avgdl = avg_lens[z]
                        if w_z <= 0 or avgdl <= 0:
                            continue
                        tf = index.postings(z, t).get(d)
                        if not tf:
                            continue
                        b_z = self.b_per_zone.get(z, 0.75)
                        dl = index.doc_length(z, d)
                        denom = (1.0 - b_z) + b_z * (dl / avgdl)
                        c_z = w_z * (tf / denom) if denom > 0 else 0.0
                        if c_z > 0:
                            zone_tfs[z] = c_z
                            pseudo_tf += c_z
                    if pseudo_tf <= 0:
                        continue
                    term_score = (
                        q_tf[t] * idf * (pseudo_tf * (self.k1 + 1.0)) / (self.k1 + pseudo_tf)
                    )
                    total += term_score
                    for z, c_z in zone_tfs.items():
                        contribs[z] += term_score * (c_z / pseudo_tf)

            if self.normalize and max_possible > 0:
                total /= max_possible
                contribs = {z: v / max_possible for z, v in contribs.items()}
            out[d] = (total, contribs)
        return out

    def zone_scores(
        self, index: ZoneIndex, terms: list[str], doc_ids: Iterable[int]
    ) -> ZoneScoreMap:
        """ZoneScorer protokol uyumluluğu için varsayılan ağırlıklarla bölge katkılarını döndürür."""
        scored = self.score_documents(index, terms, doc_ids, ZoneWeights())
        return {d: contribs for d, (_, contribs) in scored.items()}


SCORERS = {
    "boolean": lambda: BooleanZoneScorer("fraction"),
    "boolean-all": lambda: BooleanZoneScorer("all"),
    "boolean-any": lambda: BooleanZoneScorer("any"),
    "tfidf": TfIdfZoneScorer,
    "bm25": BM25ZoneScorer,
    "bm25f": BM25FScorer,
}


def get_scorer(name: str) -> ZoneScorer:
    try:
        return SCORERS[name]()
    except KeyError:
        raise ValueError(f"Bilinmeyen skorlayıcı '{name}'. Seçenekler: {sorted(SCORERS)}") from None
