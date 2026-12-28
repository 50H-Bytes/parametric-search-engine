"""Değerlendirme: IR metrikleri, tıklama modeli (CTR), qrels, havuzlama, uyum ve analiz."""

from zonesearch.evaluation.agreement import (
    AgreementReport,
    Disagreement,
    cohens_kappa,
    evaluate_agreement,
    fleiss_kappa,
    merge_qrels,
)
from zonesearch.evaluation.analysis import (
    ALPHA_PRESETS,
    CTRSensitivityRow,
    FoldResult,
    KFoldGridResult,
    PairedTResult,
    WilcoxonResult,
    breakdown_by_query_type,
    ctr_sensitivity_analysis,
    kendall_tau,
    kfold_grid_search,
    paired_t_test,
    wilcoxon_signed_rank,
)
from zonesearch.evaluation.click_model import PositionBasedModel
from zonesearch.evaluation.metrics import (
    average_precision,
    ndcg_at_k,
    precision_at_k,
    recall_at_k,
    reciprocal_rank,
)
from zonesearch.evaluation.pooling import build_pool, load_pool, save_pool
from zonesearch.evaluation.qrels import JudgedQuery, load_qrels, save_qrels

__all__ = [
    "ALPHA_PRESETS",
    "AgreementReport",
    "CTRSensitivityRow",
    "Disagreement",
    "FoldResult",
    "JudgedQuery",
    "KFoldGridResult",
    "PairedTResult",
    "PositionBasedModel",
    "WilcoxonResult",
    "average_precision",
    "breakdown_by_query_type",
    "build_pool",
    "cohens_kappa",
    "ctr_sensitivity_analysis",
    "evaluate_agreement",
    "fleiss_kappa",
    "kendall_tau",
    "kfold_grid_search",
    "load_pool",
    "load_qrels",
    "merge_qrels",
    "ndcg_at_k",
    "paired_t_test",
    "precision_at_k",
    "recall_at_k",
    "reciprocal_rank",
    "save_pool",
    "save_qrels",
    "wilcoxon_signed_rank",
]
