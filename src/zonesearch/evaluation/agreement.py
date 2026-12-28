"""Yargıcılar arası uyum (Cohen's κ, Fleiss' κ) ve çoklu qrels birleştirme.

Bağımlılıksızdır (yalnızca Python standart kütüphanesi).
"""

from __future__ import annotations

import itertools
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from statistics import median

from zonesearch.evaluation.qrels import JudgedQuery

DEFAULT_CATEGORIES = (0, 1, 2)


@dataclass(frozen=True)
class Disagreement:
    query_id: str
    query_text: str
    product_id: str
    grades: dict[str, int]

    @property
    def spread(self) -> int:
        vals = self.grades.values()
        return max(vals) - min(vals)


@dataclass(frozen=True)
class AgreementReport:
    annotators: tuple[str, ...]
    num_items: int
    exact_agreement: float
    pairwise_cohens_kappa: dict[tuple[str, str], float]
    pairwise_weighted_kappa: dict[tuple[str, str], float]
    fleiss_kappa: float | None
    disagreements: tuple[Disagreement, ...]


def cohens_kappa(
    labels_a: Sequence[int],
    labels_b: Sequence[int],
    *,
    weighted: bool = False,
    categories: Sequence[int] = DEFAULT_CATEGORIES,
) -> float:
    """İki yargıcı arasındaki Cohen's κ (ağırlıksız veya kuadratik ağırlıklı) skorunu hesaplar."""
    if len(labels_a) != len(labels_b):
        raise ValueError("Etiket dizileri aynı uzunlukta olmalıdır.")
    n = len(labels_a)
    if n == 0:
        return 0.0

    cats = tuple(categories)
    k = len(cats)
    idx = {c: i for i, c in enumerate(cats)}

    # Karışıklık matrisi O[i][j]
    obs = [[0] * k for _ in range(k)]
    for a, b in zip(labels_a, labels_b, strict=True):
        if a not in idx or b not in idx:
            raise ValueError(f"Beklenmeyen kategori değeri: ({a}, {b}); beklenen: {cats}")
        obs[idx[a]][idx[b]] += 1

    row_sums = [sum(obs[i]) for i in range(k)]
    col_sums = [sum(obs[i][j] for i in range(k)) for j in range(k)]

    if not weighted:
        p_o = sum(obs[i][i] for i in range(k)) / n
        p_e = sum(row_sums[i] * col_sums[i] for i in range(k)) / (n * n)
        if abs(1.0 - p_e) < 1e-12:
            return 1.0 if abs(p_o - 1.0) < 1e-12 else 0.0
        return (p_o - p_e) / (1.0 - p_e)

    # Kuadratik ağırlıklı Cohen's κ: w_{ij} = ((i - j) / (k - 1))^2
    denom_sq = (k - 1) ** 2 if k > 1 else 1
    weighted_obs = 0.0
    weighted_exp = 0.0
    for i in range(k):
        for j in range(k):
            w = ((i - j) ** 2) / denom_sq
            weighted_obs += w * (obs[i][j] / n)
            weighted_exp += w * ((row_sums[i] * col_sums[j]) / (n * n))

    if abs(weighted_exp) < 1e-12:
        return 1.0 if abs(weighted_obs) < 1e-12 else 0.0
    return 1.0 - (weighted_obs / weighted_exp)


def fleiss_kappa(
    ratings: Sequence[Sequence[int]],
    *,
    categories: Sequence[int] = DEFAULT_CATEGORIES,
) -> float:
    """2 veya daha fazla yargıcı için Fleiss' κ hesaplar.

    `ratings`: Her satır, bir (sorgu, ürün) çiftine tüm yargıcıların verdiği derecelerdir.
    Tüm satırların aynı sayıda yargıcıya sahip olması gerekir.
    """
    n_items = len(ratings)
    if n_items == 0:
        return 0.0

    n_raters = len(ratings[0])
    if n_raters < 2:
        raise ValueError("Fleiss' κ için en az 2 yargıcı gerekir.")

    cats = tuple(categories)
    k = len(cats)
    idx = {c: i for i, c in enumerate(cats)}

    counts: list[list[int]] = []
    for row in ratings:
        if len(row) != n_raters:
            raise ValueError("Her öğe aynı sayıda yargıcı tarafından derecelendirilmelidir.")
        c_row = [0] * k
        for val in row:
            if val not in idx:
                raise ValueError(f"Beklenmeyen kategori değeri: {val}; beklenen: {cats}")
            c_row[idx[val]] += 1
        counts.append(c_row)

    # Öğe başına uyum P_i
    p_items = [
        (sum(c * c for c in row) - n_raters) / (n_raters * (n_raters - 1))
        for row in counts
    ]
    p_bar = sum(p_items) / n_items

    # Kategori marjinal oranları p_j
    total_ratings = n_items * n_raters
    p_cats = [sum(row[j] for row in counts) / total_ratings for j in range(k)]
    p_e = sum(p * p for p in p_cats)

    if abs(1.0 - p_e) < 1e-12:
        return 1.0 if abs(p_bar - 1.0) < 1e-12 else 0.0
    return (p_bar - p_e) / (1.0 - p_e)


def evaluate_agreement(
    qrels_by_annotator: Mapping[str, Sequence[JudgedQuery]],
    *,
    categories: Sequence[int] = DEFAULT_CATEGORIES,
) -> AgreementReport:
    """Birden fazla yargıcının qrels dosyaları arasındaki uyumu ölçer."""
    annotators = tuple(sorted(qrels_by_annotator.keys()))
    if len(annotators) < 2:
        raise ValueError("Uyum hesabı için en az 2 yargıcı gerekir.")

    # Her yargıcı için {query_id: JudgedQuery} haritası
    maps: dict[str, dict[str, JudgedQuery]] = {
        name: {q.id: q for q in queries} for name, queries in qrels_by_annotator.items()
    }

    common_qids = sorted(set.intersection(*(set(m.keys()) for m in maps.values())))

    aligned_per_annotator: dict[str, list[int]] = {name: [] for name in annotators}
    matrix: list[list[int]] = []
    disagreements: list[Disagreement] = []
    exact_matches = 0

    for qid in common_qids:
        # En az bir yargıcının derecelendirdiği tüm ürünler (yazılmayanlar 0)
        doc_ids = sorted(set.union(*(set(maps[a][qid].judgments.keys()) for a in annotators)))
        q_text = maps[annotators[0]][qid].text
        for pid in doc_ids:
            grades = {a: maps[a][qid].judgments.get(pid, 0) for a in annotators}
            row = [grades[a] for a in annotators]
            matrix.append(row)
            for a in annotators:
                aligned_per_annotator[a].append(grades[a])
            if len(set(row)) == 1:
                exact_matches += 1
            else:
                disagreements.append(Disagreement(qid, q_text, pid, grades))

    num_items = len(matrix)
    exact_rate = exact_matches / num_items if num_items else 0.0

    pairwise_unweighted: dict[tuple[str, str], float] = {}
    pairwise_weighted: dict[tuple[str, str], float] = {}
    for a, b in itertools.combinations(annotators, 2):
        pairwise_unweighted[(a, b)] = cohens_kappa(
            aligned_per_annotator[a], aligned_per_annotator[b], weighted=False, categories=categories
        )
        pairwise_weighted[(a, b)] = cohens_kappa(
            aligned_per_annotator[a], aligned_per_annotator[b], weighted=True, categories=categories
        )

    fk = fleiss_kappa(matrix, categories=categories) if num_items else None
    disagreements.sort(key=lambda d: (-d.spread, d.query_id, d.product_id))

    return AgreementReport(
        annotators=annotators,
        num_items=num_items,
        exact_agreement=exact_rate,
        pairwise_cohens_kappa=pairwise_unweighted,
        pairwise_weighted_kappa=pairwise_weighted,
        fleiss_kappa=fk,
        disagreements=tuple(disagreements),
    )


def merge_qrels(
    qrels_by_annotator: Mapping[str, Sequence[JudgedQuery]],
    *,
    strategy: str = "median",
) -> list[JudgedQuery]:
    """Birden fazla yargıcının derecelerini tek bir uzlaşı (consensus) qrels listesinde birleştirir.

    `strategy`:
      - `"median"`: Medyan (buçuklu değerler en yakın tam sayıya yuvarlanır).
      - `"majority"`: Çoğunluk oyu; eşitlikte medyana düşer.
    """
    if strategy not in {"median", "majority"}:
        raise ValueError(f"Desteklenmeyen birleştirme stratejisi: {strategy!r}")

    annotators = sorted(qrels_by_annotator.keys())
    if not annotators:
        return []

    maps = {a: {q.id: q for q in qs} for a, qs in qrels_by_annotator.items()}
    all_qids = sorted(set.union(*(set(m.keys()) for m in maps.values())))

    merged: list[JudgedQuery] = []
    for qid in all_qids:
        present = [maps[a][qid] for a in annotators if qid in maps[a]]
        ref = present[0]
        doc_ids = sorted(set.union(*(set(q.judgments.keys()) for q in present)))
        judgments: dict[str, int] = {}
        for pid in doc_ids:
            grades = [q.judgments.get(pid, 0) for q in present]
            grade = _aggregate_grades(grades, strategy)
            if grade > 0:
                judgments[pid] = grade
        merged.append(
            JudgedQuery(
                id=ref.id,
                text=ref.text,
                judgments=judgments,
                filters=ref.filters,
                query_type=ref.query_type,
            )
        )
    return merged


def _aggregate_grades(grades: Sequence[int], strategy: str) -> int:
    if strategy == "majority":
        counts = Counter(grades).most_common()
        if len(counts) == 1 or counts[0][1] > counts[1][1]:
            return counts[0][0]
    return int(median(grades) + 0.5)
