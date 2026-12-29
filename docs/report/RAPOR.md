# Çok Alanlı E-Ticaret Ürün Arama Motoru — Deneysel Karşılaştırma Raporu

**Ders:** Akıllı Bilgi Erişim Sistemleri ve Metin Analitiği — Proje 1.2
**GitHub Deposu:** https://github.com/50H-Bytes/parametric-search-engine
**Tarih:** 30 Aralık 2026

| Öğrenci Numarası | Ad ve Soyad |
|---|---|
| `2309111104` | Yusuf Çetintürk |
| `2309111108` | Mert Erkoç |
| `2309111095` | Alize Ayvazoğlu |

> Bu dosya rapor iskeletidir. Bölüm sahipleri [ROADMAP.md](../ROADMAP.md) Faz 4'te.

## Özet
_(150–250 kelime: problem, yöntem, temel bulgu — ör. "en iyi ağırlık seti varsayılana göre nDCG@10'da %X artış")_

## 1. Giriş
- Problem: e-ticarette çok alanlı ürün verisi ve kullanıcı sorguları
- Katkılar

## 2. Yöntem

### 2.1 Bölgeler ve parametrik alanlar

Bir ürün kaydı iki tür bilgi içerir. **Bölgeler** serbest metindir ve sıralamaya skor üretir: başlık, marka,
açıklama (teknik özelliklerle birlikte) ve müşteri yorumları. **Parametrik alanlar** yapılandırılmış değerlerdir
ve ürünü sonuçlara alır ya da eler: fiyat, puan, kategori, marka ve stok. Marka iki rolü de taşır; "samsung"
yazan kullanıcı için skora katkı verir, `marka:samsung` yazan için filtredir.

### 2.2 Ağırlıklı bölge skoru

Her bölge için ayrı bir ters indeks tutulur. Sorgu `q` ile ürün `d` arasındaki skor, bölge skorlarının ağırlıklı
toplamıdır [1, Böl. 6.1]:

$$ \text{score}(q,d) = \sum_{i=1}^{4} g_i \cdot s_i(q,d), \qquad \sum_i g_i = 1 $$

Varsayılan ağırlıklar proje tanımından gelir: başlık 0,4; marka 0,3; açıklama 0,2; yorum 0,1. İlk üç yöntem bu
formülde farklı bir `s_i ∈ [0, 1]` kullanır; BM25F ise ağırlıkları formülün içine alır:

| Yöntem | Skor |
|---|---|
| Boolean | Sorgu terimlerinin bölgede geçme oranı (ya da hepsi/en az biri geçiyor mu) |
| TF-IDF | Bölge içinde lnc.ltc kosinüs benzerliği; idf bölge başına hesaplanır |
| BM25 | Bölge içinde Okapi BM25, sorgunun üst sınırına bölünerek [0, 1] aralığına getirilir |
| BM25F | Bölge skorları toplanmaz; terim sıklıkları ağırlıklarla birleştirilip tek doygunluk fonksiyonundan geçer [2] |

BM25F'in farkı önemlidir. Doğrusal toplamda aynı terim, geçtiği her bölgeden ayrı ayrı katkı alır. BM25F'te ise terim sıklıkları önce birleştiği için tekrarın katkısı giderek azalır.

### 2.3 Metin işleme

Bütün bölgeler ve sorgular aynı analiz zincirinden geçer: Türkçe kurallı küçük harfe çevirme (`I → ı`, `İ → i`),
kesme işaretinden sonraki ekin atılması (`Sony'den → sony`), tokenizasyon, etkisiz kelimelerin atılması,
isteğe bağlı gövdeleme ve Türkçe karakterlerin katlanması (`kulaklık → kulaklik`). Katlama sayesinde Türkçe
karakter kullanmadan yazılan sorgular da eşleşir.

Gövdeleme için iki seçenek vardır: ilk N karaktere kesme (Türkçe bilgi erişiminde ilk 5 karakterin etkili olduğu
gösterilmiştir [3]) ve Snowball. Örnek katalogdaki ön denemede ilk 5 karakter yöntemi "kablo**suz**" ile
"kablo**lu**"yu aynı terime indirdi; yani zıt anlamlı iki ürün özelliği ayırt edilemez oldu. Ayrıntılar:
[EXPERIMENT_PLAN.md §8](../EXPERIMENT_PLAN.md#8-ön-deneme-türkçe-gövdeleme).

### 2.4 Parametrik filtrelerle birleştirme

Sorgu dizgesi serbest metin ve filtrelere ayrıştırılır, örneğin `ice maker price:<150 -brand:igloo`. Farklı alanlar
VE ile, aynı alanın birden çok değeri VEYA ile birleşir. Filtreler skorlamadan **önce** uygulanır; böylece elenecek
ürünler için skor hesaplanmaz.

## 3. Sistem Mimarisi

```mermaid
flowchart LR
    RAW[(Ham veri)] --> PREP[prepare_amazon2023.py<br/>+ cleaning]
    PREP --> CAT[(Kanonik JSONL)]
    CAT --> AN[Analyzer]
    AN --> ZI[ZoneIndex<br/>4 bölge, ayrı posting listeleri]
    CAT --> PI[ParametricIndex<br/>fiyat · puan · marka · kategori · stok]
    ZI <--> DISK[(Kayıtlı indeks<br/>.idx.gz)]
    Q[/Sorgu/] --> PARSE[parse_query]
    PARSE -->|terimler| ZI
    PARSE -->|filtreler| PI
    ZI -->|adaylar| PI
    PI --> SC[Skorlayıcı + bölge ağırlıkları]
    SC --> OUT[Sıralı sonuçlar<br/>CLI · web demo · deney]
```

**Bölge başına ayrı sözlük.** Alternatif, bölge bilgisini posting'in içine yazmaktır; bu, daha küçük bir sözlük
verir [1, Şekil 6.3]. TF-IDF ve BM25 her bölge için ayrı df ve ortalama uzunluk istediğinden ayrı sözlük seçildi.

**Bağımlılıksız çekirdek.** İndeksleme, skorlama ve filtreleme yalnızca Python standart kütüphanesiyle yazıldı.
Streamlit ve Snowball isteğe bağlıdır.

**Kayıtlı indeks.** İndeks, gzip'li JSON olarak saklanır. Posting listelerinde doküman kimliklerinin kendisi yerine
aralarındaki farklar yazılır [1, Böl. 5.3]. Pickle, dosya açılırken kod çalıştırabildiği için kullanılmadı.

### 3.1 Süre ölçümleri

`scripts/benchmark.py`, Intel Core i5-12400F, Python 3.13, Windows 11, tek iş parçacığı. Süreler medyandır.

| Ürün | İndeksleme (sn) | Kaydetme (sn) | Yükleme (sn) | Dosya (MB) |
|---:|---:|---:|---:|---:|
| 1.000 | 1,49 | 0,59 | 0,30 | 2,1 |
| 3.000 | 4,64 | 1,79 | 0,78 | 6,2 |
| 6.494 | 10,52 | 4,06 | 1,65 | 13,2 |

İndeksleme süresi ürün sayısıyla yaklaşık doğrusal artar. Tam katalogda kayıtlı indeksi yüklemek, yeniden
indekslemekten 6,4 kat hızlıdır. Betik, kayıtlı indeksin tüm skorlayıcılarda taze indeksle aynı sonucu verdiğini de
denetler.

Tam katalogda sorgu süresi (10 sorgu, 5'er tekrar):

| Skorlayıcı | Medyan (ms) | p95 (ms) |
|---|---:|---:|
| Boolean | 39,1 | 95,9 |
| TF-IDF | 37,1 | 79,6 |
| BM25 | 42,7 | 90,0 |
| BM25F | 18,6 | 45,1 |

## 4. Veri

Ana katalog, Amazon Reviews 2023 veri setinin [4] *Appliances* kategorisinden üretildi. Bu kaynak dört bölgeyi,
fiyatı, puanı ve kategori ağacını birlikte sunar. Ham verideki 94.327 üründen fiyatı, markası, kategorisi ya da en az
5 puanı olmayanlar ve yinelenen ilanlar elendi; 33.776 ürün kaldı.

Kalan ürünlerin %90'ı yedek parça ve aksesuardı. Bu yüzden 3.247 cihazın tamamı alındı ve aynı sayıda parça rastgele
seçildi (tohum 42). Katalog 6.494 üründen oluşur. Sınırlamanın etkisi, cihaz adı içeren altı sorguda (ice maker,
refrigerator, portable washer, range hood, dishwasher, cooktop) ilk 10 sonuçtaki parçalar sayılarak ölçüldü:

| Aynı boyutta katalog | TF-IDF | BM25F |
|---|---:|---:|
| Doğal dağılım (%90 parça) | 44/60 | 25/60 |
| Sınırlı (%50 parça) | 25/60 | 18/60 |

Ürün başına en faydalı bulunan en fazla 20 yorum, her biri en fazla 500 karakter olacak şekilde tutuldu (toplam
64.181 yorum). Amaç, binlerce yorumu olan ürünlerin neredeyse her sorguyla eşleşmesini önlemektir.

| Bölge | Sözlük boyutu | Ortalama terim |
|---|---:|---:|
| Başlık | 14.051 | 17,03 |
| Marka | 2.379 | 1,33 |
| Açıklama + teknik özellikler | 62.598 | 201,80 |
| Yorumlar | 30.849 | 349,33 |

Yorum bölgesi başlıktan yaklaşık 20 kat uzundur. Bölge başına uzunluk normalizasyonu bu nedenle gereklidir.

**Sınırlılıklar.** Cihaz/parça oranı yapaydır ve gerçek katalog dağılımını yansıtmaz. En faydalı yorumların seçilmesi
ayrıntılı yorumları öne çıkarır. Veri İngilizcedir ve stok bilgisi içermez; Türkçe metin işleme ve stok filtresi
yalnızca 28 ürünlük örnek katalogda sınanabilir. Eleme adımlarının tam dökümü: [DATA.md §4](../DATA.md).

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

1. C. D. Manning, P. Raghavan, H. Schütze. *Introduction to Information Retrieval*. Cambridge University Press, 2008.
2. S. Robertson, H. Zaragoza, M. Taylor. "Simple BM25 Extension to Multiple Weighted Fields". CIKM 2004.
3. F. Can ve diğ. "Information Retrieval on Turkish Texts". JASIST, 2008.
4. Y. Hou ve diğ. "Bridging Language and Items for Retrieval and Recommendation". arXiv:2403.03952, 2024.
