# experiments/

- `configs/weight_sets.json` — karşılaştırılan bölge ağırlığı setleri (yeni set eklemek için düzenleyin)
- `run_full_experiment.py` — tüm deney adımlarını (ağırlık setleri, simplex ızgara, k-fold CV, Wilcoxon/t-test, CTR duyarlılık, stemming ablasyonu) tek komutta koşar
- `plots.py` — deney çıktılarından rapor grafikleri (`weight_sets_ndcg.png`, `weight_sets_ctr.png`, `simplex_heatmap_ndcg.png`, `query_type_breakdown.png`, `ctr_sensitivity_tau.png`) üretir
- `results/` — yerel deney çıktıları (`summary.csv`, `summary.md`, `report_summary.md`); git'e girmez

```bash
# Temel CLI deneyleri
zonesearch evaluate --scorers boolean tfidf bm25 bm25f
zonesearch evaluate --grid-step 0.1 --scorers tfidf

# Uçtan uca deney + grafik üretimi (pip install -e ".[exp]" gerekir)
python experiments/run_full_experiment.py \
    --data data/sample/products.json \
    --qrels data/sample/qrels.json \
    --out-dir experiments/results/sample_full \
    --figures-dir docs/report/figures

# Sadece grafikleri yeniden üretmek için
python experiments/plots.py --results-dir experiments/results/sample_full --out-dir docs/report/figures
```

Deney tasarımı: [docs/EXPERIMENT_PLAN.md](../docs/EXPERIMENT_PLAN.md)
