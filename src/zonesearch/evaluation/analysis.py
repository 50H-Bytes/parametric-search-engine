"""Deneysel analiz: istatistiksel anlamlılık, k-fold ızgara doğrulaması, CTR duyarlılığı ve kırılım.

Çekirdek kütüphane ilkesi gereği bağımlılıksızdır (yalnızca Python standart kütüphanesi).
"""

from __future__ import annotations

import math
import random
from collections import defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from statistics import mean

from zonesearch.engine import SearchEngine
from zonesearch.evaluation.click_model import DEFAULT_ATTRACTIVENESS, PositionBasedModel
from zonesearch.evaluation.experiment import METRICS, RunResult, evaluate, simplex_grid
from zonesearch.evaluation.qrels import JudgedQuery
from zonesearch.scoring import ZoneWeights

ALPHA_PRESETS: dict[str, dict[int, float]] = {
    "pessimistic": {0: 0.02, 1: 0.25, 2: 0.70},
    "default": dict(DEFAULT_ATTRACTIVENESS),
    "optimistic": {0: 0.10, 1: 0.55, 2: 0.95},
}


@dataclass(frozen=True)
class WilcoxonResult:
    statistic: float
    p_value: float
    n_nonzero: int
    mean_diff: float
    significant_05: bool


@dataclass(frozen=True)
class PairedTResult:
    t_statistic: float
    p_value: float
    df: int
    mean_diff: float
    significant_05: bool


@dataclass(frozen=True)
class CTRSensitivityRow:
    eta: float
    alpha_name: str
    ranking: tuple[str, ...]
    scores: dict[str, float]
    kendall_tau_vs_baseline: float


@dataclass(frozen=True)
class FoldResult:
    fold: int
    best_weights: ZoneWeights
    train_score: float
    test_score: float
    baseline_test_score: float


@dataclass(frozen=True)
class KFoldGridResult:
    scorer: str
    metric: str
    k_folds: int
    folds: tuple[FoldResult, ...]
    mean_test_score: float
    mean_baseline_score: float
    out_of_fold_per_query: dict[str, float]
    baseline_per_query: dict[str, float]


def wilcoxon_signed_rank(x: Sequence[float], y: Sequence[float]) -> WilcoxonResult:
    """Eşleştirilmiş iki örneklem için iki yönlü Wilcoxon signed-rank testi.

    `x` ve `y` aynı sorgu sırasındaki metrik değerleridir (ör. en iyi ağırlık vs. varsayılan).
    """
    if len(x) != len(y):
        raise ValueError("Örneklem dizileri aynı uzunlukta olmalıdır.")
    diffs = [a - b for a, b in zip(x, y, strict=True)]
    mean_d = mean(diffs) if diffs else 0.0
    nonzero = [d for d in diffs if abs(d) > 1e-12]
    n = len(nonzero)
    if n == 0:
        return WilcoxonResult(statistic=0.0, p_value=1.0, n_nonzero=0, mean_diff=mean_d, significant_05=False)

    # Mutlak farklara göre ortalama sıralama (tie-aware)
    indexed = sorted(enumerate(nonzero), key=lambda item: abs(item[1]))
    ranks = [0.0] * n
    tie_counts: list[int] = []
    i = 0
    while i < n:
        j = i + 1
        while j < n and abs(abs(indexed[j][1]) - abs(indexed[i][1])) <= 1e-12:
            j += 1
        avg_rank = (i + 1 + j) / 2.0
        for k in range(i, j):
            ranks[indexed[k][0]] = avg_rank
        if j - i > 1:
            tie_counts.append(j - i)
        i = j

    w_plus = sum(r for d, r in zip(nonzero, ranks, strict=True) if d > 0)
    w_minus = sum(r for d, r in zip(nonzero, ranks, strict=True) if d < 0)
    w = min(w_plus, w_minus)

    # Küçük n ve eşitlik yoksa kesin dağılım; aksi halde süreklilik düzeltmeli normal yaklaşım
    if n <= 14 and not tie_counts:
        p_val = _wilcoxon_exact_two_sided(n, w)
    else:
        mu = n * (n + 1) / 4.0
        tie_corr = sum(t**3 - t for t in tie_counts) / 48.0
        var = n * (n + 1) * (2 * n + 1) / 24.0 - tie_corr
        if var <= 0:
            p_val = 1.0
        else:
            z = (abs(w - mu) - 0.5) / math.sqrt(var)
            z = max(z, 0.0)
            p_val = min(1.0, math.erfc(z / math.sqrt(2.0)))

    return WilcoxonResult(
        statistic=w,
        p_value=p_val,
        n_nonzero=n,
        mean_diff=mean_d,
        significant_05=p_val < 0.05,
    )


def _wilcoxon_exact_two_sided(n: int, w: float) -> float:
    """Eşitlik yokken 1..n işaretli sıralar toplamı için kesin iki yönlü p-değeri."""
    max_s = n * (n + 1) // 2
    dp = [0] * (max_s + 1)
    dp[0] = 1
    for r in range(1, n + 1):
        for s in range(max_s, r - 1, -1):
            dp[s] += dp[s - r]
    cutoff = int(math.floor(w + 1e-9))
    tail = sum(dp[: cutoff + 1])
    total = 1 << n
    return min(1.0, 2.0 * tail / total)


def paired_t_test(x: Sequence[float], y: Sequence[float]) -> PairedTResult:
    """Eşleştirilmiş iki yönlü Student t-testi."""
    if len(x) != len(y):
        raise ValueError("Örneklem dizileri aynı uzunlukta olmalıdır.")
    n = len(x)
    if n < 2:
        mean_d = (x[0] - y[0]) if n == 1 else 0.0
        return PairedTResult(0.0, 1.0, 0, mean_d, False)

    diffs = [a - b for a, b in zip(x, y, strict=True)]
    mean_d = mean(diffs)
    var = sum((d - mean_d) ** 2 for d in diffs) / (n - 1)
    if var <= 1e-24:
        return PairedTResult(0.0, 1.0, n - 1, mean_d, False)

    t_stat = mean_d / math.sqrt(var / n)
    df = n - 1
    p_val = _student_t_two_sided_p(abs(t_stat), df)
    return PairedTResult(t_stat, p_val, df, mean_d, p_val < 0.05)


def _student_t_two_sided_p(t_abs: float, df: int) -> float:
    """Student-t dağılımı iki yönlü p-değeri: I_{df / (df + t^2)}(df/2, 1/2)."""
    x = df / (df + t_abs * t_abs)
    return min(1.0, max(0.0, _reg_incomplete_beta(x, df / 2.0, 0.5)))


def _reg_incomplete_beta(x: float, a: float, b: float) -> float:
    """Düzenlenmiş eksik beta fonksiyonu I_x(a, b) (Lentz sürekli kesir yöntemi)."""
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    bt = math.exp(
        math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b) + a * math.log(x) + b * math.log(1.0 - x)
    )
    if x < (a + 1.0) / (a + b + 2.0):
        return bt * _betacf(a, b, x) / a
    return 1.0 - bt * _betacf(b, a, 1.0 - x) / b


def _betacf(a: float, b: float, x: float) -> float:
    fpmin = 1e-30
    qab, qap, qam = a + b, a + 1.0, a - 1.0
    c = 1.0
    d = 1.0 - qab * x / qap
    if abs(d) < fpmin:
        d = fpmin
    d = 1.0 / d
    h = d
    for m in range(1, 201):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1.0 + aa * d
        if abs(d) < fpmin:
            d = fpmin
        c = 1.0 + aa / c
        if abs(c) < fpmin:
            c = fpmin
        d = 1.0 / d
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 + aa * d
        if abs(d) < fpmin:
            d = fpmin
        c = 1.0 + aa / c
        if abs(c) < fpmin:
            c = fpmin
        d = 1.0 / d
        delta = d * c
        h *= delta
        if abs(delta - 1.0) < 1e-12:
            break
    return h


def kendall_tau(x: Sequence[float], y: Sequence[float]) -> float:
    """Eşitliklere duyarlı Kendall's τ-b sıralama korelasyonu."""
    if len(x) != len(y):
        raise ValueError("Diziler aynı uzunlukta olmalıdır.")
    n = len(x)
    if n < 2:
        return 0.0

    concordant = 0
    discordant = 0
    ties_x = 0
    ties_y = 0
    for i in range(n):
        for j in range(i + 1, n):
            dx = x[i] - x[j]
            dy = y[i] - y[j]
            tx = abs(dx) <= 1e-12
            ty = abs(dy) <= 1e-12
            if tx and ty:
                continue
            if tx:
                ties_x += 1
            elif ty:
                ties_y += 1
            elif dx * dy > 0:
                concordant += 1
            else:
                discordant += 1

    denom = math.sqrt((concordant + discordant + ties_x) * (concordant + discordant + ties_y))
    if denom == 0.0:
        return 0.0
    return (concordant - discordant) / denom


def ctr_sensitivity_analysis(
    engine: SearchEngine,
    queries: Sequence[JudgedQuery],
    weight_sets: Mapping[str, ZoneWeights],
    scorer: str,
    *,
    etas: Sequence[float] = (0.5, 1.0, 1.5),
    alpha_presets: Mapping[str, Mapping[int, float]] | None = None,
    baseline_eta: float = 1.0,
    baseline_alpha: str = "default",
) -> list[CTRSensitivityRow]:
    """Farklı PBM (η, α) ayarlarında ağırlık seti sıralamalarının kararlılığını (Kendall τ) ölçer."""
    presets = dict(alpha_presets) if alpha_presets is not None else dict(ALPHA_PRESETS)
    names = list(weight_sets.keys())

    # Önce tüm ağırlık setleri için sıralı listeleri bir kez hesapla
    ranked_cache: dict[str, dict[str, list[str]]] = {}
    for name, weights in weight_sets.items():
        ranked_cache[name] = {
            q.id: [
                r.product.id
                for r in engine.search(q.text, filters=q.filters, weights=weights, scorer=scorer)
            ]
            for q in queries
        }

    def _scores_for(eta: float, alpha: Mapping[int, float]) -> dict[str, float]:
        cm = PositionBasedModel(eta=eta, attractiveness=alpha)
        return {
            name: mean(cm.expected_ctr(ranked_cache[name][q.id], q.judgments, 10) for q in queries)
            for name in names
        }

    base_alpha_map = presets.get(baseline_alpha, DEFAULT_ATTRACTIVENESS)
    base_scores = _scores_for(baseline_eta, base_alpha_map)
    base_vec = [base_scores[n] for n in names]

    rows: list[CTRSensitivityRow] = []
    for eta in etas:
        for alpha_name, alpha_map in presets.items():
            scores = _scores_for(eta, alpha_map)
            ranking = tuple(sorted(names, key=lambda n: -scores[n]))
            vec = [scores[n] for n in names]
            tau = kendall_tau(base_vec, vec)
            rows.append(
                CTRSensitivityRow(
                    eta=eta,
                    alpha_name=alpha_name,
                    ranking=ranking,
                    scores=scores,
                    kendall_tau_vs_baseline=tau,
                )
            )
    return rows


def kfold_grid_search(
    engine: SearchEngine,
    queries: Sequence[JudgedQuery],
    scorer: str,
    *,
    step: float = 0.1,
    k_folds: int = 5,
    seed: int = 42,
    metric: str = "nDCG@10",
    baseline_weights: ZoneWeights | None = None,
) -> KFoldGridResult:
    """Aşırı uyumu önlemek için k-katlı çapraz doğrulamalı simplex ızgara araması.

    Her katlamada en iyi ağırlıklar eğitim sorgularında seçilir, dışarıda bırakılan test
    sorgularında değerlendirilir ve varsayılan ağırlıklarla karşılaştırılır.
    """
    if k_folds < 2 or k_folds > len(queries):
        raise ValueError(f"k_folds 2 ile sorgu sayısı ({len(queries)}) arasında olmalıdır.")

    base_w = baseline_weights or ZoneWeights()
    grid_points = list(simplex_grid(step))

    # Her ızgara noktası için sorgu başına metrikleri bir kez hesapla
    grid_runs: list[RunResult] = [
        evaluate(engine, queries, w, scorer=scorer, name=name) for name, w in grid_points
    ]
    baseline_run = evaluate(engine, queries, base_w, scorer=scorer, name="baseline")

    qids = [q.id for q in queries]
    shuffled = list(qids)
    random.Random(seed).shuffle(shuffled)

    fold_buckets: list[list[str]] = [[] for _ in range(k_folds)]
    for idx, qid in enumerate(shuffled):
        fold_buckets[idx % k_folds].append(qid)

    folds: list[FoldResult] = []
    oof_scores: dict[str, float] = {}
    base_scores: dict[str, float] = {qid: baseline_run.per_query[qid][metric] for qid in qids}

    for f_idx in range(k_folds):
        test_qids = fold_buckets[f_idx]
        test_set = set(test_qids)
        train_qids = [q for q in qids if q not in test_set]

        best_run = max(
            grid_runs,
            key=lambda r: mean(r.per_query[q][metric] for q in train_qids),
        )
        train_score = mean(best_run.per_query[q][metric] for q in train_qids)
        test_score = mean(best_run.per_query[q][metric] for q in test_qids)
        base_test = mean(base_scores[q] for q in test_qids)

        for q in test_qids:
            oof_scores[q] = best_run.per_query[q][metric]

        folds.append(
            FoldResult(
                fold=f_idx + 1,
                best_weights=best_run.weights,
                train_score=train_score,
                test_score=test_score,
                baseline_test_score=base_test,
            )
        )

    return KFoldGridResult(
        scorer=scorer,
        metric=metric,
        k_folds=k_folds,
        folds=tuple(folds),
        mean_test_score=mean(oof_scores[q] for q in qids),
        mean_baseline_score=mean(base_scores[q] for q in qids),
        out_of_fold_per_query=oof_scores,
        baseline_per_query=base_scores,
    )


def breakdown_by_query_type(
    run_result: RunResult,
    queries: Sequence[JudgedQuery],
) -> dict[str, dict[str, float]]:
    """Deney sonuçlarını `query_type` (navigational / product_type / attribute) bazında kırar."""
    grouped: dict[str, list[str]] = defaultdict(list)
    for q in queries:
        label = q.query_type or "unspecified"
        if q.id in run_result.per_query:
            grouped[label].append(q.id)

    out: dict[str, dict[str, float]] = {}
    for label, qids in sorted(grouped.items()):
        out[label] = {
            m: mean(run_result.per_query[qid][m] for qid in qids)
            for m in METRICS
        }
    return out
