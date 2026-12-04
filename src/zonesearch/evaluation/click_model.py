"""Tahmini CTR için Position-Based Click Model (PBM).

Gerçek tıklama logumuz olmadığı için CTR, alaka yargılarından simüle edilir:

    P(tık | sıra r, doküman d) = γ_r · α(rel_d)

γ_r      : kullanıcının r. sıradaki sonucu inceleme (examination) olasılığı = 1 / r^η
α(rel)   : incelenen sonucun çekiciliği (attractiveness), alaka derecesine bağlı

Metrikler:
    expected_ctr(k)    : sorgu başına en az bir tıklama olasılığı = 1 - Π (1 - P_r)
    expected_clicks(k) : sorgu başına beklenen tıklama sayısı = Σ P_r

Parametreler (η, α) deneyde duyarlılık analiziyle değiştirilmelidir (bkz. docs/EXPERIMENT_PLAN.md).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field

DEFAULT_ATTRACTIVENESS = {0: 0.05, 1: 0.4, 2: 0.85}


@dataclass(frozen=True)
class PositionBasedModel:
    eta: float = 1.0
    attractiveness: Mapping[int, float] = field(
        default_factory=lambda: dict(DEFAULT_ATTRACTIVENESS)
    )

    def examination(self, rank: int) -> float:
        return 1.0 / rank**self.eta

    def click_probabilities(
        self, ranked: Sequence[str], judgments: Mapping[str, int], k: int = 10
    ) -> list[float]:
        return [
            self.examination(r) * self.attractiveness.get(judgments.get(d, 0), 0.0)
            for r, d in enumerate(ranked[:k], start=1)
        ]

    def expected_ctr(self, ranked: Sequence[str], judgments: Mapping[str, int], k: int = 10) -> float:
        p_no_click = 1.0
        for p in self.click_probabilities(ranked, judgments, k):
            p_no_click *= 1.0 - p
        return 1.0 - p_no_click

    def expected_clicks(
        self, ranked: Sequence[str], judgments: Mapping[str, int], k: int = 10
    ) -> float:
        return sum(self.click_probabilities(ranked, judgments, k))
