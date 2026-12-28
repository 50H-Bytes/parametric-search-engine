# Yol Haritası ve Görev Dağılımı

> Teslim tarihi: **____** (doldurun) — haftalar buna göre kaydırılabilir.
> Her görev GitHub'da bir **issue** olarak açılmalı, sahibine atanmalı ve PR ile kapatılmalı.

## Roller

| Kişi | Ana sorumluluk | Teslim çıktısındaki payı |
|---|---|---|
| **Mert** | Ekip koordinasyonu, repo/CI, **veri hattı ve indeks** | Kütüphane (veri + indeks), entegrasyon |
| **Yusuf** | **Sıralama ve sorgu**, kullanıcı arayüzleri | Kütüphane (skorlama + filtre), CLI, Web demo |
| **Alize** | **Değerlendirme ve deney**, rapor | Deneysel karşılaştırma raporu |
| *Herkes* | Alaka yargıları (qrels), kod incelemesi (PR review), sunum | |

Roller öneridir; ekip toplantısında değiştirilebilir. Her PR'ı sahibi dışında **en az bir kişi** inceler.

## Mevcut durum (Faz 0 — tamamlandı ✅)

- [x] Repo iskeleti, paket yapısı, CI (pytest + ruff)
- [x] Kanonik veri şeması + JSON/JSONL/CSV yükleyici
- [x] Türkçe-duyarlı analyzer
- [x] Bölgesel ters indeks
- [x] Weighted zone score: Boolean + TF-IDF (lnc.ltc) skorlayıcılar
- [x] Parametrik filtreler + `anahtar:değer` sorgu ayrıştırıcı
- [x] CLI (`search`, `repl`, `stats`, `evaluate`), Streamlit demo
- [x] Metrikler (P@k, R@k, AP, RR, nDCG), PBM click modeli, deney koşucusu
- [x] Örnek Türkçe veri + örnek qrels, 41 birim testi

## Faz 1 — Veri (Hafta 1–2)

| # | Görev | Sahip |
|---|---|---|
| 1.1 | Veri seti kararı (bkz. Açık kararlar) | Herkes |
| 1.2 ✅ | `scripts/prepare_amazon2023.py`: indirme talimatı, örnekleme, temizleme → `data/processed/*.jsonl` | Mert |
| 1.3 ✅ | Yorum sayısı/uzunluğu sınırlama, kategori ağacı normalizasyonu | Mert |
| 1.4 ✅ | İndeksi diske kaydet/yükle (`ZoneIndex.save/load`) + büyük veride süre ölçümü | Mert |
| 1.5 | Sorgu kümesi taslağı (≥30 sorgu, 3 tip) | Alize |

## Faz 2 — Sıralama ve sorgu (Hafta 2–3)

| # | Görev | Sahip |
|---|---|---|
| 2.1 | **BM25F** skorlayıcı (`ZoneScorer` protokolü) + testler | Yusuf |
| 2.2 | Sorgu dili genişletme: negatif filtre (`-marka:x`), stok/kargo gibi yeni alanlar (veri izin verirse) | Yusuf |
| 2.3 ✅ | Türkçe stemming seçenekleri (prefix-N, Snowball-TR/EN; Zemberek JVM gerektirdiği için elendi) | Mert |
| 2.4 | Ayrı `SPECS` bölgesi seçeneği (5 bölgeli varyant) | Yusuf |
| 2.5 | Eşitlik bozucu olarak puan × log(puan sayısı) / popülerlik | Yusuf |

## Faz 3 — Değerlendirme (Hafta 3–4)

| # | Görev | Sahip |
|---|---|---|
| 3.1 | Yargı yönergesi (örneklerle 0/1/2 tanımları) | Alize |
| 3.2 | Basit yargılama aracı (CLI ya da Streamlit sayfası: sorgu → havuz → 0/1/2 butonları → qrels.json) | Alize |
| 3.3 | Havuzlama + qrels oluşturma (her sorgu ≥2 yargıcı) | **Herkes** |
| 3.4 | Yargıcılar arası uyum (Cohen/Fleiss κ) | Alize |
| 3.5 | Deney koşuları: ağırlık setleri, ızgara, skorlayıcı, stemming ablasyonu | Alize |
| 3.6 | İstatistiksel test (Wilcoxon) + train/test ayrımı + CTR duyarlılık analizi | Alize |
| 3.7 | Grafikler (ısı haritası, bar chart) — `experiments/plots.py` | Alize |

## Faz 4 — Arayüz, rapor, sunum (Hafta 4–5)

| # | Görev | Sahip |
|---|---|---|
| 4.1 | Web demo: sonuç kartlarında eşleşen terim vurgulama, ağırlık presetleri, "neden bu sonuç?" paneli | Yusuf |
| 4.2 | CLI cilası, README'de ekran görüntüleri | Yusuf |
| 4.3 ✅ | Rapor: yöntem + mimari bölümleri | Mert |
| 4.4 | Rapor: deney + sonuç + tartışma bölümleri | Alize |
| 4.5 | Rapor: sistem/arayüz bölümü | Yusuf |
| 4.6 | Sunum + demo provası | Herkes |

## Açık kararlar

| Karar | Seçenekler | Karar | Tarih |
|---|---|---|---|
| Ana veri seti | Amazon Reviews 2023 (+ESCI qrels) / Flipkart / Türkçe kendi katalog | Amazon Reviews 2023, Appliances (ekip onayı bekleniyor) | 27.12.2026 |
| Veri dili | İngilizce / Türkçe / ikisi | | |
| Demo arayüzü | Streamlit (mevcut) / FastAPI + HTML | | |
| Rapor formatı | Markdown → PDF / LaTeX (Overleaf) / Word | | |
| Haftalık toplantı | gün/saat | | |
