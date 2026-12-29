# Deney sonuçları (Amazon Appliances, 6.494 ürün, 36 sorgu)

Raporun 6. ve 7. bölümlerinin sayısal kaynağıdır. Grafikler: [`../figures/`](../figures).

```bash
python experiments/run_full_experiment.py --data data/processed/appliances.jsonl \
    --qrels data/qrels/qrels_appliances.json --out-dir experiments/results/appliances_full \
    --figures-dir docs/report/figures
```

| Dosya | İçerik |
|---|---|
| `deney_ozeti.md` | Çapraz doğrulama, anlamlılık testleri, CTR duyarlılığı, İngilizce katalogda gövdeleme |
| `agirlik_setleri.csv` | 8 ağırlık seti × 4 skorlayıcı |
| `izgara.csv` | 286 ağırlık kombinasyonu (`tfidf`) |
| `sorgu_tipi.csv` | Sorgu tipine göre kırılım (`tfidf`) |
| `ctr_duyarlilik.csv`, `istatistik.json` | Kendall τ; Wilcoxon ve t-testi ayrıntıları |
| `turkce_govdeleme.csv` | Gövdeleme ablasyonu, 28 ürünlük Türkçe örnek katalog |

## Yargılar

`data/qrels/qrels_appliances.json`, Alize ve Yusuf'un yargılarının medyanıdır (1.741 çift). Medyan buçuklu
çıkarsa yukarı yuvarlanır: 0/1 → 1, 0/2 → 1, 1/2 → 2.

| Sorgu tipi | Çift | Cohen κ | 0'a karşı 2 verilen |
|---|---:|---:|---:|
| Marka | 476 | 0,82 | 0 |
| Ürün tipi | 629 | 0,57 | 2 |
| Özellik | 636 | 0,37 | 83 |
| **Toplam** | **1.741** | **0,62** (kuadratik 0,73) | **85** |

## Yorumlarken dikkat

- Izgara, çapraz doğrulama, sorgu tipi, CTR ve anlamlılık sonuçları yalnızca `tfidf` içindir.
- Özellik sorgularında uyum düşüktür; bu gruptaki farklar temkinli yorumlanmalıdır.
- En iyi skorlayıcı yargıcıya göre değişir: Alize'nin yargılarında `bm25` (0,810), Yusuf'unkilerde `boolean`
  (0,807), uzlaşıda `boolean` (0,848). Skorlayıcı sıralaması kesin bir bulgu olarak sunulmamalıdır.
- `title_heavy` ile varsayılan arasındaki fark sınırdadır (Wilcoxon p = 0,054; t-testi p = 0,036). İkili
  testlerde çoklu karşılaştırma düzeltmesi yapılmamıştır.
- q11 (`galanz microwave`, en fazla 150 USD) için alakalı ürün yoktur; bütün ayarlarda 0 alır.
- Isı haritası `review = 0,1` kesitidir. Bütün ızgaranın en iyisi (0,5 / 0,1 / 0,1 / 0,3) bu kesitte görünmez.
- İlk 10 sonuçtaki 11.492 kaydın 3'ü havuz dışındadır ve 0 sayılmıştır.
