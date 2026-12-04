# experiments/

- `configs/weight_sets.json` — karşılaştırılan bölge ağırlığı setleri (yeni set eklemek için düzenleyin)
- `results/` — `zonesearch evaluate` çıktıları (`summary.csv`, `summary.md`); git'e girmez

```bash
zonesearch evaluate --scorers boolean tfidf                # hazır setler
zonesearch evaluate --grid-step 0.1 --scorers tfidf        # simplex ızgarası
```

Deney tasarımı: [docs/EXPERIMENT_PLAN.md](../docs/EXPERIMENT_PLAN.md)
