# Çok Alanlı E-Ticaret Ürün Arama Motoru — Deneysel Karşılaştırma Raporu

**Ders:** Akıllı Bilgi Erişim Sistemleri ve Metin Analitiği
**Ekip:** Mert · Yusuf · Alize
**Tarih:** ____

> Bu dosya rapor iskeletidir. Bölüm sahipleri [ROADMAP.md](../ROADMAP.md) Faz 4'te.

## Özet
_(150–250 kelime: problem, yöntem, temel bulgu — ör. "en iyi ağırlık seti varsayılana göre nDCG@10'da %X artış")_

## 1. Giriş
- Problem: e-ticarette çok alanlı ürün verisi ve kullanıcı sorguları
- Katkılar

## 2. Teorik Arka Plan
_(bkz. [THEORY.md](../THEORY.md) — özetlenecek)_

## 3. Sistem Mimarisi
_(bkz. [ARCHITECTURE.md](../ARCHITECTURE.md) — diyagram + bileşenler)_

## 4. Veri
- Veri seti, örnekleme, temizleme
- `zonesearch stats` tablosu (bölge başına sözlük boyutu / ortalama uzunluk)

## 5. Deney Düzeni

### 5.1 Sorgu kümesi ve havuzlama

Amazon Reviews 2023 (*Appliances*, 6.494 ürün) kataloğu için üç kategoride dengeli **36 sorgu** hazırlandı
([`data/qrels/queries_appliances.json`](../../data/qrels/queries_appliances.json)):

- **12 marka / navigational sorgu** (ör. `frigidaire ice maker`, `ge water filter`, `bosch dishwasher`),
- **12 ürün tipi sorgusu** (ör. `ice maker`, `portable washing machine`, `range hood`),
- **12 özellik / sıfat sorgusu** (ör. `quiet dishwasher`, `fast nugget ice maker`, `compact apartment washer`).

Bu sorguların **6'sı** fiyat, puan veya negatif marka koşulu içeren **parametrik filtrelerle** eşleştirilmiştir
(ör. `ice maker` + `max_price: 150, exclude_brands: ["igloo"]`).

Her sorgu için 4 skorlayıcı (`boolean`, `tfidf`, `bm25`, `bm25f`) × 8 ağırlık setinin ilk **10** sonuçlarının
birleşimi alınarak kör (tohum `42` ile karıştırılmış) değerlendirme havuzu oluşturuldu
([`data/qrels/pool.json`](../../data/qrels/pool.json)): toplam **1.741 `(sorgu, ürün)` çifti**
(sorgu başına ortalama **48,4** aday; en az 20, en fazla 85).

### 5.2 Alaka yargıları ve yargıcılar arası uyum

Aday çiftler [`docs/JUDGING_GUIDELINES.md`](../JUDGING_GUIDELINES.md) yönergesine göre `0` (alakasız),
`1` (kısmen alakalı — farklı marka, eksik özellik veya uyumlu yedek parça) ve `2` (tam alakalı — doğru cihaz,
varsa marka/özellik ve filtre uyumu) ölçeğinde [`app/judge_app.py`](../../app/judge_app.py) üzerinden en az iki
ekip üyesi tarafından bağımsız olarak yargılanır. Uyum **Cohen's κ** (ağırlıksız ve kuadratik ağırlıklı) ve
**Fleiss' κ** (`zonesearch.evaluation.agreement`) ile ölçülür; anlaşmazlıklar uzlaşıya bağlanır.

### 5.3 Ağırlık setleri, metrikler ve istatistiksel doğrulama

- **Ağırlık setleri:** 8 ön tanımlı set ([`experiments/configs/weight_sets.json`](../../experiments/configs/weight_sets.json))
  ve 0,1 adımlı simplex ızgarası (286 kombinasyon).
- **Skorlayıcılar:** `boolean`, `tfidf`, `bm25`, `bm25f`.
- **Metrikler:** `P@5`, `nDCG@10` (birincil), `MRR`, `MAP` ile Position-Based Click Model (PBM) tabanlı
  `ExpCTR@10` ve `ExpClicks@10` (varsayılan `η = 1.0`, `α = {0: 0.05, 1: 0.40, 2: 0.85}`).
- **İstatistiksel analiz ve aşırı uyum kontrolü:** Izgara aramasında iyimser yanlılığı önlemek için **5-katlı
  çapraz doğrulama** (`kfold_grid_search`), eşleştirilmiş **Wilcoxon signed-rank** ve **paired t-test**
  (`α = 0.05`), PBM duyarlılığı için `η ∈ {0.5, 1.0, 1.5}` × 3 çekicilik senaryosunda **Kendall's τ**
  (`experiments/run_full_experiment.py`) kullanılır. Türkçe gövdeleme ablasyonu (`prefix_len ∈ {None, 4, 5, 6}`)
  28 ürünlük Türkçe örnek katalogda raporlanır.

## 6. Sonuçlar
### 6.1 Ağırlık setleri karşılaştırması
| Ağırlık seti | Skorlayıcı | P@5 | nDCG@10 | MRR | MAP | ExpCTR@10 |
|---|---|---|---|---|---|---|
| | | | | | | |

### 6.2 Izgara araması
_(ısı haritası)_

### 6.3 Sorgu tipine göre kırılım

### 6.4 İstatistiksel anlamlılık

### 6.5 CTR duyarlılık analizi

### 6.6 Nitel örnekler

## 7. Tartışma
- Hipotezler (H1–H6) doğrulandı mı?
- Geçerlilik tehditleri

## 8. Sonuç ve Gelecek Çalışmalar

## Kaynaklar
