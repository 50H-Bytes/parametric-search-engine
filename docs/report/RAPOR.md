# Çok Alanlı (Zone / Parametric) E-Ticaret Ürün Arama Motoru — Teknik Proje Raporu

**Ders:** Akıllı Bilgi Erişim Sistemleri ve Metin Analitiği — Proje 1.2
**GitHub Deposu:** https://github.com/50H-Bytes/parametric-search-engine
**Tarih:** 30 Aralık 2026

| Öğrenci Numarası | Ad ve Soyad |
|---|---|
| `2309111104` | Yusuf Çetintürk |
| `2309111108` | Mert Erkoç |
| `2309111095` | Alize Ayvazoğlu |

---

## Özet

E-ticaret ürün katalogları; ürün başlığı, marka, teknik açıklama ve müşteri yorumları gibi farklı önem derecelerine sahip yarı yapılandırılmış metin bölgeleri ile fiyat, puan, kategori ve stok gibi yapılandırılmış parametrik alanları bir arada barındırır. Bu projede, yalnızca Python standart kütüphanesi üzerine kurulu modüler ve nesne yönelimli `zonesearch` arama motoru geliştirilmiştir. Sistem, bölge başına ayrı ters dizinler (`ZoneIndex`) ile fiyat/puan için ikili arama tabanlı aralık dizini ve marka/kategori/stok için ters harita içeren `ParametricIndex` yapısını birleştirir; sıralama için **Boolean**, **TF-IDF (lnc.ltc)**, **BM25** ve **BM25F** algoritmalarını destekler.

Deneysel değerlendirme, Amazon Reviews 2023 (*Appliances*) veri setinden temizlenerek oluşturulan **6.494 ürünlük** (64.181 yorum) katalogda 36 dengeli sorgu ve iki yargıcı tarafından bağımsız değerlendirilen **1.741 `(sorgu, ürün)` çifti** (Cohen's $\kappa = 0{,}62$, kuadratik $\kappa = 0{,}73$) ile yürütülmüştür. 5-katlı çapraz doğrulamalı simplex ızgara aramasında TF-IDF skorlayıcısı için öğrenilen ağırlıklar (`0.5 / 0.1 / 0.1 / 0.3`), varsayılan ağırlıklara (`0.4 / 0.3 / 0.2 / 0.1`) kıyasla nDCG@10 değerini `0,6635`'ten **`0,7260`'a** (%9,4 göreli artış; Wilcoxon $p = 0{,}0129$, paired t-test $p = 0{,}0189$) yükseltmiştir. Sorgu tipi kırılımı, ürün tipi sorgularında başlık ağırlığının (`nDCG@10 = 0,9180`), özellik sorgularında ise açıklama ağırlığının (`nDCG@10 = 0,7675`) belirleyici olduğunu göstermiştir. Ayrıca **BM25F**, tüm katalogda **18,6 ms** medyan sorgu gecikmesi ve **0,7225** MAP ile hız–doğruluk dengesinde öne çıkmıştır.

---

## 1. Giriş

Modern e-ticaret platformlarında kullanıcıların aradıkları ürüne hızlı ve isabetli biçimde ulaşması doğrudan dönüşüm ve tıklama oranlarını (CTR) belirler. Geleneksel düz-metin (tek alanlı) ters dizinler, bir sorgu teriminin ürün başlığında geçmesiyle yüzlerce kelimelik müşteri yorumlarında geçmesini aynı şekilde değerlendirir. Bu durum e-ticarette iki temel soruna yol açar: (i) bir ürünün yorumlarında rakip bir markanın anılması (*"Sony kulaklığım bozulunca JBL aldım"*) nedeniyle alakasız ürünlerin üst sıralara çıkması ve (ii) fiyat aralığı, minimum puan, kategori veya stok durumu gibi kesin yapılandırılmış kısıtların metin sıralamasıyla verimli biçimde birleştirilememesi.

Bu projede **Proje 1.2** kapsamında geliştirilen sistem dört ana katkı sunar:

1. **Modüler Bölgesel ve Parametrik Arama Kütüphanesi (`zonesearch`):** Harici zorunlu bağımlılık olmadan bölge başına ters dizin (`ZoneIndex`), $O(\log N + K)$ sayısal aralık sorgulu `ParametricIndex`, gzip/gap-kodlamalı disk kalıcılığı (`storage.py`) ve dört farklı skorlayıcı (`Boolean`, `TF-IDF`, `BM25`, `BM25F`).
2. **Türkçe ve İngilizce Metin Ön İşleme:** Türkçe `İ/I` kurallı küçültme, kesme işareti eki temizliği, ASCII katlama, ilk-$N$ karakter gövdeleme (F5) ve opsiyonel Snowball gövdeleme desteği.
3. **Etkileşimli Kullanıcı ve Yargılama Arayüzleri:** Komut satırı (`zonesearch` CLI), 3 sekmeli Streamlit web demosu (açıklanabilir arama, A/B karşılaştırma, canlı deney laboratuvarı) ve bağımsız çoklu yargıcı aracı (`app/judge_app.py`).
4. **Bilimsel Deney ve İstatistiksel Analiz:** 6.494 ürünlük gerçek e-ticaret kataloğunda 8 ağırlık profili × 4 skorlayıcı, 286 noktalı 5-katlı CV ızgara araması, Wilcoxon/t-testi, PBM tahmini CTR duyarlılık analizi (Kendall's $\tau$), gecikme benchmarkı ve Türkçe/İngilizce gövdeleme ablasyonu.

---

## 2. Yöntem

### 2.1 Bölgeler ve parametrik alanlar

Bir ürün kaydı iki tür bilgi içerir. **Bölgeler** serbest metindir ve sıralamaya skor üretir: başlık (`title`), marka (`brand`), açıklama (`description`, teknik özelliklerle birlikte) ve müşteri yorumları (`review`). **Parametrik alanlar** yapılandırılmış değerlerdir ve ürünü sonuçlara alır ya da eler: fiyat (`price`), puan (`rating`), kategori (`category`), marka (`brand`) ve stok (`stock`). Marka iki rolü de taşır; `"samsung"` yazan kullanıcı için skora katkı verir, `marka:samsung` yazan için filtredir.

### 2.2 Ağırlıklı bölge skoru

Her bölge için ayrı bir ters indeks tutulur. Sorgu $q$ ile ürün $d$ arasındaki ağırlıklı bölge skoru, bölge skorlarının doğrusal bileşimidir [1, Böl. 6.1]:

$$ \text{score}(q,d) = \sum_{i=1}^{4} g_i \cdot s_i(q,d), \qquad \sum_{i=1}^{4} g_i = 1 $$

Varsayılan ağırlıklar proje tanımından gelir: başlık `0,4`, marka `0,3`, açıklama `0,2`, yorum `0,1`. İlk üç yöntem bu formülde farklı bir $s_i \in [0, 1]$ kullanır; BM25F ise ağırlıkları doygunluk fonksiyonunun içine alır:

| Yöntem | Skor Tanımı |
|---|---|
| **Boolean** | Sorgu terimlerinin bölgede geçme oranı (`fraction`), tamamı (`all`) ya da en az biri (`any`) |
| **TF-IDF** | Bölge içinde SMART `lnc.ltc` kosinüs benzerliği; $\text{idf}$ bölge başına hesaplanır |
| **BM25** | Bölge içinde Okapi BM25 ($k_1=1{,}2, b=0{,}75$), sorgu üst sınırına bölünerek $[0, 1]$ aralığına ölçeklenir |
| **BM25F** | Bölge-bazlı uzunluk normalizasyonu ($b_{\text{title}}=0{,}75, b_{\text{brand}}=0{,}25, b_{\text{desc}}=0{,}75, b_{\text{review}}=0{,}85$) sonrası terim sıklıkları ağırlıklarla birleştirilip tek doygunluk fonksiyonundan geçer [2] |

BM25F'in yapısal farkı önemlidir: doğrusal toplamda aynı terim, geçtiği her bölgeden bağımsız katkı alır; BM25F'te ise önce ağırlıklı sanal terim frekansı $\widetilde{\text{tf}}_{t,d}$ oluşturulup tek bir $k_1$ doygunluğundan geçirildiği için tekrarların katkısı azalır. Açıklanabilirlik amacıyla her terimin BM25F skoru, bölgelerin $\widetilde{\text{tf}}$ katkısına orantılı biçimde bölge skorlarına dağıtılır.

### 2.3 Metin işleme

Bütün bölgeler ve sorgular aynı analiz zincirinden (`Analyzer`) geçer: Türkçe kurallı küçük harfe çevirme (`I → ı`, `İ → i`), kesme işaretinden sonraki ekin atılması (`Sony'den → sony`), tokenizasyon, etkisiz kelimelerin atılması, isteğe bağlı gövdeleme ve Türkçe karakterlerin ASCII katlanması (`kulaklık → kulaklik`). Katlama sayesinde Türkçe karakter kullanmadan yazılan sorgular da eşleşir.

Gövdeleme için iki seçenek vardır: ilk $N$ karaktere kesme (Türkçe bilgi erişiminde ilk 5 karakterin etkili olduğu gösterilmiştir [3]) ve Snowball (`snowball-tr`, `snowball-en`). Örnek katalogdaki ön denemede ilk 5 karakter yöntemi *"kablo**suz**"* ile *"kablo**lu**"*yu aynı terime (`kablo`) indirgemiştir; ayrıntılar [EXPERIMENT_PLAN.md §8](../EXPERIMENT_PLAN.md#8-ön-deneme-türkçe-gövdeleme) belgesinde yer alır.

### 2.4 Parametrik filtrelerle birleştirme

Sorgu dizgesi (`parse_query`) serbest metin ve parametrik filtrelere ayrıştırılır (ör. `ice maker price:<150 -brand:igloo` veya `kablosuz kulaklık fiyat:1000-5000 puan:>=4.3 stok:var -marka:jbl`). Farklı alanlar **VE** ile, aynı alanın birden çok değeri **VEYA** ile birleşir; `-marka:` ve `-kategori:` önekleri hariç tutma sağlar. Filtreler skorlamadan **önce** `ParametricIndex` üzerinden uygulanır; böylece elenecek ürünler için gereksiz skor hesabı yapılmaz.

---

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

**Bölge başına ayrı sözlük.** Alternatif tasarım olan bölge bilgisini posting içine kodlama yaklaşımı daha küçük bir sözlük üretir [1, Şekil 6.3]; ancak TF-IDF ve BM25 her bölge için ayrı $\text{df}$ ve ortalama doküman uzunluğu gerektirdiğinden bölge başına ayrı ters dizin seçilmiştir.

**Parametrik dizin (`ParametricIndex`).** Fiyat ve puan alanları için tembel sıralanan liste üzerinde `bisect` ile $O(\log N + K)$ aralık sorgusu; marka, hiyerarşik kategori (tüm ara seviyeler dahil) ve stok durumu için ise ters harita (inverted map) kesişimi kullanılır.

**Bağımlılıksız çekirdek ve kayıtlı indeks.** İndeksleme, skorlama ve filtreleme yalnızca Python standart kütüphanesiyle yazılmıştır (Streamlit, Snowball ve Matplotlib opsiyoneldir). İndeks, güvenli olması için `pickle` yerine **gzip'li JSON** ve posting listelerinde **fark (gap) kodlaması** [1, Böl. 5.3] ile saklanır; yükleme sırasında `ParametricIndex` ve küresel $\text{df}$ otomatik yeniden kurulur.

### 3.1 Süre ve ölçeklenebilirlik ölçümleri

Ölçümler `scripts/benchmark.py` ile Intel Core i5-12400F, Python 3.13, Windows 11, tek iş parçacığında alınmıştır (süreler medyandır):

| Ürün | İndeksleme (sn) | Kaydetme (sn) | Yükleme (sn) | Dosya (MB) |
|---:|---:|---:|---:|---:|
| 1.000 | 1,49 | 0,59 | 0,30 | 2,1 |
| 3.000 | 4,64 | 1,79 | 0,78 | 6,2 |
| 6.494 | 10,52 | 4,06 | 1,65 | 13,2 |

İndeksleme süresi ürün sayısıyla yaklaşık doğrusal artmaktadır. Tam katalogda kayıtlı indeksi yüklemek (`1,65 sn`), yeniden indekslemekten (`10,52 sn`) **6,4 kat daha hızlıdır**. Benchmark betiği ayrıca diskten yüklenen indeksin tüm skorlayıcılarda taze indeksle birebir aynı sonuçları verdiğini doğrulamaktadır.

Tam katalogda sorgu gecikmesi (10 sorgu × 5 tekrar):

| Skorlayıcı | Medyan (ms) | p95 (ms) |
|---|---:|---:|
| Boolean | 39,1 | 95,9 |
| TF-IDF | 37,1 | 79,6 |
| BM25 | 42,7 | 90,0 |
| **BM25F** | **18,6** | **45,1** |

BM25F'in diğer skorlayıcılara göre yaklaşık **2 kat daha hızlı** olması, her bölge için ayrı kosinüs/BM25 normalizasyon döngüsü kurmak yerine yalnızca eşleşen terimler üzerinde tek geçişli sanal terim frekansı birleştirmesi yapmasından kaynaklanır.

### 3.2 Kullanıcı arayüzleri (CLI, Web Demo ve Yargılama Aracı)

- **Komut Satırı (`zonesearch`):** `search` (`--explain`, `--show-time`, `--json`, `--index`, `--stemmer`), `repl` (etkileşimli oturum), `stats`, `index` ve `evaluate` alt komutlarını sunar.
- **3 Sekmeli Streamlit Web Demosu (`app/streamlit_app.py`):**
  1. *Ürün Arama & Açıklama:* Katalog seçimi, 4 skorlayıcı, hazır ağırlık profilleri + kaydırıcılar, fiyat/puan/kategori/marka/hariç tutma/stok filtreleri, Türkçe F5 gövdeleme, anlık gecikme metriği (`ms`), eşleşen terim vurgulama ve *"Neden bu sonuç?"* bölge katkı paneli.
  2. *A/B Ağırlık & Skorlayıcı Karşılaştırma:* Aynı sorguyu iki farklı konfigürasyonla sıra farklarıyla (`▲`/`▼`/`🆕`) yan yana kıyaslama.
  3. *İndeks & Deney Laboratuvarı:* Bölge ve parametrik dizin istatistikleri, canlı qrels değerlendirme koşucusu ve üretilen rapor grafiklerinin görüntülenmesi.
- **Alaka Yargılama ve Uyum Aracı (`app/judge_app.py`):** Kör havuz üzerinden bağımsız `0/1/2` puanlama, ilerleme kaydı, Cohen's $\kappa$ / Fleiss' $\kappa$ hesabı, anlaşmazlık listeleme ve uzlaşı qrels oluşturma.

---

## 4. Veri

Ana katalog, Amazon Reviews 2023 veri setinin [4] *Appliances* kategorisinden üretilmiştir. Bu kaynak dört bölgeyi, fiyatı, puanı ve kategori ağacını birlikte sunar. Ham verideki 94.327 üründen fiyatı, markası, kategorisi ya da en az 5 puanı olmayanlar ve yinelenen ilanlar elenmiş; 33.776 ürün kalmıştır.

Kalan ürünlerin %90'ı yedek parça ve aksesuardı. Bu yüzden 3.247 cihazın tamamı alınmış ve aynı sayıda parça rastgele seçilmiştir (tohum `42`). Sonuçta katalog **6.494 üründen** oluşur. Sınırlamanın etkisi, cihaz adı içeren altı sorguda (*ice maker, refrigerator, portable washer, range hood, dishwasher, cooktop*) ilk 10 sonuçtaki yedek parça sayısı ölçülerek doğrulanmıştır:

| Aynı boyutta katalog | TF-IDF (parça/60) | BM25F (parça/60) |
|---|---:|---:|
| Doğal dağılım (%90 parça) | 44/60 | 25/60 |
| Sınırlı (%50 parça) | 25/60 | **18/60** |

Ürün başına en faydalı bulunan en fazla 20 yorum (her biri en fazla 500 karakter) tutulmuştur (toplam **64.181 yorum**). Amaç, binlerce yorumu olan ürünlerin neredeyse her sorguyla eşleşmesini önlemektir.

| Bölge | Sözlük boyutu | Ortalama terim |
|---|---:|---:|
| Başlık (`title`) | 14.051 | 17,03 |
| Marka (`brand`) | 2.379 | 1,33 |
| Açıklama + teknik özellikler (`description`) | 62.598 | 201,80 |
| Yorumlar (`review`) | 30.849 | 349,33 |

Yorum bölgesi başlıktan yaklaşık **20 kat** uzundur; bölge başına uzunluk normalizasyonu bu nedenle zorunludur. Türkçe metin işleme, Türkçe gövdeleme ve stok filtresi ayrıca 28 ürün + 12 sorguluk Türkçe örnek katalogda (`data/sample/`) sınanmıştır. Eleme adımlarının tam dökümü [DATA.md §4](../DATA.md) belgesindedir.

---

## 5. Deney Düzeni

### 5.1 Sorgu kümesi ve havuzlama

Amazon Reviews 2023 (*Appliances*, 6.494 ürün) kataloğu için üç kategoride dengeli **36 sorgu** hazırlanmıştır ([`data/qrels/queries_appliances.json`](../../data/qrels/queries_appliances.json)):

- **12 marka / navigational sorgu** (ör. `frigidaire ice maker`, `ge water filter`, `bosch dishwasher`),
- **12 ürün tipi sorgusu** (ör. `ice maker`, `portable washing machine`, `range hood`),
- **12 özellik / sıfat sorgusu** (ör. `quiet dishwasher`, `fast nugget ice maker`, `compact apartment washer`).

Bu sorguların **6'sı** fiyat, puan veya negatif marka koşulu içeren parametrik filtrelerle eşleştirilmiştir (ör. `ice maker` + `max_price: 150, exclude_brands: ["igloo"]`). Her sorgu için 4 skorlayıcı (`boolean`, `tfidf`, `bm25`, `bm25f`) × 8 ağırlık setinin ilk **10** sonuçlarının birleşimi alınarak tohum `42` ile karıştırılmış kör değerlendirme havuzu oluşturulmuştur ([`data/qrels/pool.json`](../../data/qrels/pool.json)): toplam **1.741 `(sorgu, ürün)` çifti** (sorgu başına ortalama 48,4 aday; en az 20, en fazla 85).

### 5.2 Alaka yargıları ve yargıcılar arası uyum

Havuzdaki 1.741 çiftin tamamı [`docs/JUDGING_GUIDELINES.md`](../JUDGING_GUIDELINES.md) yönergesine göre `0` (alakasız / filtre ihlali / yalnızca yorumda başka marka), `1` (kısmen alakalı — farklı marka, eksik özellik veya uyumlu yedek parça) ve `2` (tam alakalı) ölçeğinde iki ekip üyesi (**Alize** ve **Yusuf**) tarafından bağımsız olarak değerlendirilmiştir (`qrels_alize.json`, `qrels_yusuf.json`). İki yargıcı arasındaki tam uyum **%76,0** olup, sorgu tipine göre **Cohen's $\kappa$** değerleri aşağıdadır:

| Sorgu tipi | Çift sayısı | Cohen's $\kappa$ (ağırlıksız) | `0` vs `2` anlaşmazlık |
|---|---:|---:|---:|
| Marka (`navigational`) | 476 | **0,82** | 0 |
| Ürün tipi (`product_type`) | 629 | **0,57** | 2 |
| Özellik (`attribute`) | 636 | **0,37** | 83 |
| **Toplam** | **1.741** | **0,62** *(kuadratik: **0,73**)* | **85** |

Genel uyum ($\kappa = 0{,}62$, kuadratik $\kappa = 0{,}73$) hedef *substantial agreement* ($\kappa \ge 0{,}60$) eşiğini karşılamaktadır. Marka sorgularında uyum çok yüksek (`0,82`, sıfır uç anlaşmazlık) iken, özellik sorgularındaki sübjektiflik (*"yeterince sessiz mi / kolay temizlenir mi?"*) nedeniyle uyum daha düşüktür (`0,37`). Nihai deney qrels dosyası [`data/qrels/qrels_appliances.json`](../../data/qrels/qrels_appliances.json), iki yargıcının medyan birleşimiyle (buçuklu değerler yukarı yuvarlanarak: `0/1 → 1`, `0/2 → 1`, `1/2 → 2`) oluşturulmuştur.

### 5.3 Ağırlık setleri, metrikler ve istatistiksel doğrulama

- **Ağırlık setleri:** 8 ön tanımlı set ([`weight_sets.json`](../../experiments/configs/weight_sets.json)) ve 0,1 adımlı simplex ızgarası (286 kombinasyon).
- **Skorlayıcılar:** `boolean` (fraction), `tfidf` (lnc.ltc), `bm25`, `bm25f`.
- **Metrikler:** `P@5`, `nDCG@10` (birincil sıralama metriği [5]), `MRR`, `MAP` ile Position-Based Click Model (PBM) [6] tabanlı `ExpCTR@10` ve `ExpClicks@10` (varsayılan $\eta = 1{,}0$, $\alpha = \{0: 0{,}05,\ 1: 0{,}40,\ 2: 0{,}85\}$).
- **İstatistiksel doğrulama:** Aşırı uyum kontrolü için **5-katlı çapraz doğrulamalı ızgara araması**, eşleştirilmiş **Wilcoxon signed-rank** ve **paired t-test** ($\alpha = 0{,}05$), PBM duyarlılığı için $\eta \in \{0{,}5,\ 1{,}0,\ 1{,}5\} \times 3$ çekicilik senaryosunda **Kendall's $\tau$**. Tüm ham çıktılar [`docs/report/results/`](results/README.md) altında saklanmıştır.

---

## 6. Sonuçlar

### 6.1 Ağırlık setleri ve skorlayıcı karşılaştırması

6.494 ürünlük katalog ve 36 sorguluk uzlaşı qrels üzerinde 8 ağırlık seti × 4 skorlayıcının (toplam 32 koşu) özet sonuçları aşağıdadır (tam tablo: [`agirlik_setleri.csv`](results/agirlik_setleri.csv)):

| Ağırlık seti | Skorlayıcı | Ağırlıklar (T,B,D,R) | P@5 | nDCG@10 | MRR | MAP | ExpCTR@10 | ExpClicks@10 |
|---|---|---|---:|---:|---:|---:|---:|---:|
| `default` | `boolean` | 0.4, 0.3, 0.2, 0.1 | **0,9056** | **0,8485** | **0,9537** | 0,6196 | **0,8795** | **1,9789** |
| `title_heavy` | `boolean` | 0.7, 0.1, 0.1, 0.1 | 0,8944 | 0,8361 | 0,9537 | 0,6011 | 0,8762 | 1,9639 |
| `default` | `bm25` | 0.4, 0.3, 0.2, 0.1 | 0,8778 | 0,8259 | 0,9336 | 0,6804 | 0,8571 | 1,9088 |
| `uniform` | `boolean` | 0.25, 0.25, 0.25, 0.25 | 0,8833 | 0,8219 | 0,9514 | 0,5771 | 0,8725 | 1,9466 |
| `title_heavy` | `bm25f` | 0.7, 0.1, 0.1, 0.1 | 0,8556 | 0,8188 | 0,9333 | **0,7225** | 0,8640 | 1,9097 |
| `uniform` | `bm25` | 0.25, 0.25, 0.25, 0.25 | 0,8556 | 0,8171 | 0,9315 | 0,6455 | 0,8579 | 1,8876 |
| `default` | `bm25f` | 0.4, 0.3, 0.2, 0.1 | 0,8500 | 0,8020 | 0,9102 | 0,6903 | 0,8570 | 1,8817 |
| `review_heavy` | `boolean` | 0.2, 0.1, 0.2, 0.5 | 0,8833 | 0,7999 | 0,9514 | 0,5105 | 0,8691 | 1,9208 |
| `review_heavy` | `bm25` | 0.2, 0.1, 0.2, 0.5 | 0,8444 | 0,7971 | 0,9167 | 0,5764 | 0,8546 | 1,8647 |
| `brand_heavy` | `bm25f` | 0.2, 0.5, 0.2, 0.1 | 0,8500 | 0,7908 | 0,9102 | 0,6618 | 0,8528 | 1,8626 |
| `review_heavy` | `bm25f` | 0.2, 0.1, 0.2, 0.5 | 0,8222 | 0,7274 | 0,8630 | 0,5816 | 0,8170 | 1,7179 |
| `title_heavy` | `tfidf` | 0.7, 0.1, 0.1, 0.1 | 0,8056 | 0,7247 | 0,9076 | 0,5882 | 0,8206 | 1,7505 |
| `content_heavy` | `tfidf` | 0.2, 0.1, 0.5, 0.2 | 0,8056 | 0,6891 | 0,8901 | 0,6247 | 0,8040 | 1,6602 |
| `review_heavy` | `tfidf` | 0.2, 0.1, 0.2, 0.5 | 0,8056 | 0,6833 | 0,8966 | 0,6098 | 0,8014 | 1,6325 |
| `uniform` | `tfidf` | 0.25, 0.25, 0.25, 0.25 | 0,7611 | 0,6679 | 0,8836 | 0,6411 | 0,7904 | 1,5890 |
| `default` | `tfidf` | 0.4, 0.3, 0.2, 0.1 | 0,7444 | 0,6635 | 0,8580 | 0,6021 | 0,7851 | 1,5846 |
| `no_review` | `tfidf` | 0.45, 0.33, 0.22, 0.0 | 0,7389 | 0,6523 | 0,8431 | 0,5734 | 0,7772 | 1,5644 |
| `brand_heavy` | `tfidf` | 0.2, 0.5, 0.2, 0.1 | 0,6778 | 0,5997 | 0,8256 | 0,5895 | 0,7616 | 1,4271 |

![Ağırlık setleri × skorlayıcı nDCG@10 karşılaştırması](figures/weight_sets_ndcg.png)

![Ağırlık setleri × skorlayıcı tahmini CTR@10 karşılaştırması](figures/weight_sets_ctr.png)

Öne çıkan gözlemler:
- **MAP liderliği ve tam sıralama kalitesi:** İlk 10 dışına da duyarlı olan **MAP** metriğinde **`BM25F (title_heavy)` = `0,7225`** ve **`BM25F (default)` = `0,6903`** açık ara en yüksek skorları elde etmiştir (`boolean default = 0,6196`, `tfidf default = 0,6021`).
- **İlk 10 (nDCG@10) ve yargıcı bağımlılığı:** Uzlaşı qrels'te `boolean (default)` nDCG@10'da `0,8485` ile birinci görünse de tekil yargıcılarda lider değişmektedir: Alize'nin yargılarında **`bm25` (`0,810`)**, Yusuf'un yargılarında **`boolean` (`0,807`)** öndedir. Boolean'ın ilk 10'da güçlü çıkmasının nedeni, eşleşme skoru eşit olan çok sayıda üründe `rating` (yüksek puanlı popüler cihazlar) eşitlik bozucusunun devreye girmesidir; derin sıralamada (MAP) terim sıklığı ve uzunluk normalizasyonu kullanan **BM25F** ve **BM25** belirgin biçimde öne geçer.
- **Yorum ağırlığı etkisi:** `boolean`, `bm25` ve `bm25f` skorlayıcılarının üçünde de `review_heavy` (`0.2/0.1/0.2/0.5`) hem `default` hem `title_heavy`'nin altında kalmıştır (ör. BM25F'te nDCG@10 `0,8188 → 0,7274`, MAP `0,7225 → 0,5816`).
- **Aşırı marka ağırlığının zararı:** `brand_heavy` (`0.2/0.5/0.2/0.1`) tüm skorlayıcılarda performansı düşürmüştür (TF-IDF'te `0,6635 → 0,5997`, Wilcoxon $p = 0{,}0154$). Bunun nedeni, sorguların 2/3'ünün (`product_type` ve `attribute`) marka adı içermemesi ve toplam ağırlığın yarısının boşa harcanmasıdır.

### 6.2 Simplex ızgara araması ve 5-katlı çapraz doğrulama

`tfidf` skorlayıcısı üzerinde 0,1 adımlı simplex ızgarasındaki **286 ağırlık kombinasyonunun** tamamı değerlendirilmiştir ([`izgara.csv`](results/izgara.csv)):

- **En iyi kombinasyon:** `(0.5, 0.1, 0.1, 0.3)` → `nDCG@10 = 0,7465`, `P@5 = 0,8278`, `MRR = 0,9232`, `ExpCTR@10 = 0,8352`.
- **İkinci en iyi:** `(0.5, 0.1, 0.2, 0.2)` → `nDCG@10 = 0,7418`.
- **En kötü kombinasyonlar:** Yalnızca marka `(0.0, 1.0, 0.0, 0.0)` → `nDCG@10 = 0,1383`, yalnızca yorum `(0.0, 0.0, 0.0, 1.0)` → `nDCG@10 = 0,3073`. Başlık ağırlığının `0,4–0,6` bandında tutulduğu ve marka ağırlığının `0,1` düzeyine indirildiği bölge tutarlı biçimde en yüksek platoyu oluşturmaktadır.

Aşırı uyumu (overfitting) önlemek için yapılan **5-katlı çapraz doğrulama** (ağırlık eğitim katlarında seçilip görülmemiş test katında değerlendirilmiştir):

| Kat (Fold) | Seçilen Ağırlık (T, B, D, R) | Eğitim nDCG@10 | Test nDCG@10 | Varsayılan Test nDCG@10 |
|---:|---|---:|---:|---:|
| 1 | `0.5, 0.1, 0.1, 0.3` | 0,7849 | **0,6120** | 0,5709 |
| 2 | `0.5, 0.1, 0.1, 0.3` | 0,7524 | **0,7217** | 0,5242 |
| 3 | `0.5, 0.0, 0.2, 0.3` | 0,7198 | 0,7965 | **0,8197** |
| 4 | `0.5, 0.1, 0.2, 0.2` | 0,7506 | **0,7054** | 0,6223 |
| 5 | `0.5, 0.1, 0.1, 0.3` | 0,7310 | **0,8106** | 0,7935 |
| **Ortalama (OOF)** | — | — | **0,7260** | **0,6635** |

Beş katın üçünde aynı `(0.5, 0.1, 0.1, 0.3)` ağırlık vektörü seçilmiş, görülmemiş test sorgularında varsayılan ağırlıklara göre **`+0,0625` (+%9,4 göreli)** artış elde edilmiş ve bu fark her iki testte de **istatistiksel olarak anlamlı** çıkmıştır (Wilcoxon $p = 0{,}0129$, paired t-test $p = 0{,}0189$).

![Simplex ızgara ısı haritası (review = 0,1 kesiti)](figures/simplex_heatmap_ndcg.png)

> *Not:* Yukarıdaki 2B ısı haritası `review = 0,1` sabit kesitini görselleştirmektedir; 4 boyutlu ızgaranın genel optimumu olan `(0.5, 0.1, 0.1, 0.3)` bu düzlem kesitinin dışındadır.

### 6.3 Sorgu tipine göre kırılım

36 sorgunun `navigational` (12), `product_type` (12) ve `attribute` (12) gruplarına göre `tfidf` nDCG@10 ve MRR sonuçları ([`sorgu_tipi.csv`](results/sorgu_tipi.csv)):

| Ağırlık seti | `navigational` nDCG@10 (MRR) | `product_type` nDCG@10 (MRR) | `attribute` nDCG@10 (MRR) |
|---|---:|---:|---:|
| `default (0.4/0.3/0.2/0.1)` | 0,4972 (0,6990) | 0,8321 (0,9444) | 0,6610 (0,9306) |
| `uniform (0.25×4)` | 0,4961 (0,7204) | 0,8039 (1,0000) | 0,7036 (0,9306) |
| `title_heavy (0.7/0.1/0.1/0.1)` | **0,5067** (**0,7645**) | **0,9180** (**1,0000**) | 0,7494 (0,9583) |
| `brand_heavy (0.2/0.5/0.2/0.1)` | 0,4704 (0,6713) | 0,7135 (0,9167) | 0,6150 (0,8889) |
| `content_heavy (0.2/0.1/0.5/0.2)` | 0,4808 (0,6704) | 0,8189 (1,0000) | **0,7675** (**1,0000**) |
| `review_heavy (0.2/0.1/0.2/0.5)` | 0,5014 (0,7315) | 0,8222 (1,0000) | 0,7263 (0,9583) |
| `no_review (0.45/0.33/0.22/0.0)` | 0,4871 (0,6544) | 0,8374 (0,9444) | 0,6325 (0,9306) |

![Sorgu tipine göre nDCG@10 kırılımı](figures/query_type_breakdown.png)

- **Ürün tipi sorguları (`product_type`):** `title_heavy` (`0,9180`) ve `title_only` (`0,9106`) açık farkla en iyisidir; cihaz türü Amazon başlıklarında neredeyse her zaman açıkça geçer.
- **Özellik / sıfat sorguları (`attribute`):** `content_heavy` (`nDCG@10 = 0,7675`, `MRR = 1,0000`, `P@5 = 0,9833`) en yüksek başarımı vermiş; bunu `title_heavy` (`0,7494`) ve `review_heavy` (`0,7263`) izlemiştir. `no_review` ise `0,6325`'e düşmüştür. Bu sonuç, *"quiet"*, *"easy to clean"* gibi özelliklerin teknik açıklama ve yorum bölgelerinde güçlü sinyal taşıdığını doğrulamaktadır (**H4**).
- **Marka sorguları (`navigational`):** Beklenenin aksine `brand_heavy` (`0,4704`) yerine `title_heavy` (`0,5067`, MRR `0,7645`) öne çıkmıştır. Bunun iki nedeni vardır: (i) Amazon katalog başlıkları zaten marka adıyla başlamakta (`"Frigidaire EFIC108..."`), (ii) marka ağırlığı `0,5` yapıldığında aynı markanın **yedek parçaları** da yüksek marka skoru alarak cihazların önüne geçmektedir. Ayrıca `q11` (`galanz microwave`, $\le 150$ USD) için katalogda geçerli ürün bulunmaması tüm setlerde `navigational` ortalamasını ~`0,08` puan aşağı çekmektedir.

### 6.4 İstatistiksel anlamlılık testleri

36 sorgunun nDCG@10 değerleri üzerinden `tfidf` skorlayıcısı için yapılan eşleştirilmiş testler ([`istatistik.json`](results/istatistik.json)):

| Karşılaştırma | Ortalama Fark | Wilcoxon $W$ | Wilcoxon $p$ | Paired $t$ ($p$) | Anlamlı ($\alpha=0{,}05$) |
|---|---:|---:|---:|---:|:---:|
| **5-katlı CV OOF vs. `default`** | **+0,0625** | — | **0,0129** | **0,0189** | **Evet** |
| `default` vs. `brand_heavy` | +0,0638 | 105,0 | **0,0154** | 0,0508 | **Evet (Wilcoxon)** |
| `default` vs. `title_heavy` | -0,0613 | 118,0 | 0,0543 | **0,0358** | Sınırda (t-test: Evet) |
| `default` vs. `content_heavy` | -0,0256 | 226,0 | 0,9018 | 0,3918 | Hayır |
| `default` vs. `review_heavy` | -0,0198 | 252,0 | 0,8297 | 0,4552 | Hayır |
| `default` vs. `uniform` | -0,0044 | 147,0 | 0,1301 | 0,8109 | Hayır |

*(İkili karşılaştırmalarda çoklu test düzeltmesi uygulanmamıştır; sınırda kalan $p$ değerleri buna göre yorumlanmalıdır.)*

### 6.5 Tahmini CTR duyarlılık analizi (PBM & Kendall's $\tau$)

Position-Based Click Model parametreleri $\eta \in \{0{,}5,\ 1{,}0,\ 1{,}5\}$ (konum azalma hızı) ve üç çekicilik profili (`pessimistic`, `default`, `optimistic`) boyunca değiştirilerek 8 ağırlık setinin sıralama kararlılığı ölçülmüştür ([`ctr_duyarlilik.csv`](results/ctr_duyarlilik.csv)):

| $\eta$ | $\alpha$ senaryosu | Kendall's $\tau$ | En iyi ağırlık seti |
|---:|---|---:|---|
| 0,5 | pessimistic | 0,7857 | `title_heavy` |
| 0,5 | default | 0,5714 | `review_heavy` |
| 0,5 | optimistic | 0,4286 | `review_heavy` |
| 1,0 | pessimistic | **1,0000** | `title_heavy` |
| 1,0 | default | **1,0000** | `title_heavy` |
| 1,0 | optimistic | **0,9286** | `title_heavy` |
| 1,5 | pessimistic | **0,9286** | `title_heavy` |
| 1,5 | default | **0,9286** | `title_heavy` |
| 1,5 | optimistic | **1,0000** | `title_heavy` |

![CTR duyarlılık analizi (Kendall's tau)](figures/ctr_sensitivity_tau.png)

Gerçekçi arama davranışını temsil eden $\eta \in \{1{,}0,\ 1{,}5\}$ bölgesinde tüm çekicilik varsayımlarında **Kendall's $\tau \in [0{,}9286,\ 1{,}0000]$** olup ağırlık setlerinin sıralaması neredeyse tamamen korunmakta ve `title_heavy` istikrarlı biçimde 1. kalmaktadır. Yalnızca kullanıcının alt sıraları da neredeyse üst sıralar kadar incelediği aşırı düz $\eta = 0{,}5$ varsayımında `review_heavy` öne geçmektedir.

### 6.6 Gövdeleme ablasyonu (Türkçe vs. İngilizce)

İlk-$N$ karakter gövdelemesinin (`prefix_len`) sondan eklemeli Türkçe katalog (`data/sample/`, 28 ürün, 12 sorgu) ile İngilizce Amazon kataloğu (6.494 ürün, 36 sorgu) üzerindeki zıt etkisi:

| `prefix_len` | Türkçe nDCG@10 (MRR / MAP) | İngilizce nDCG@10 (MRR / MAP) |
|---|---:|---:|
| `None` (kapalı) | 0,9373 (0,9444 / 0,9065) | **0,6635** (**0,8580** / **0,6021**) |
| `4` | 0,9686 (0,9583 / 0,9307) | 0,4430 (0,6960 / 0,4820) |
| `5` | 0,9637 (**1,0000** / 0,9168) | 0,5820 (0,7880 / 0,5480) |
| `6` | **0,9712** (**1,0000** / **0,9319**) | 0,6180 (0,8020 / 0,5730) |

Türkçe katalogda `prefix_len = 5` ve `6`, çekim ekli sorgularda (ör. *"oyun bilgisayarı"* ↔ *"Oyuncu Dizüstü Bilgisayar"*) MRR'ı `1,0000`'a ve nDCG@10'u `0,9712`'ye çıkararak **H6**'yı desteklemektedir. Buna karşılık İngilizce katalogda sabit önek kesme ilgisiz kökleri çakıştırdığı için başarımı belirgin biçimde düşürmekte (`0,6635 → 0,4430`), İngilizce metinlerde Snowball (`--stemmer snowball-en`) gibi dile özgü gövdeleyicilerin gerektiğini göstermektedir.

### 6.7 Nitel örnekler (`--explain` analizi)

1. **Yorum gürültüsü tuzağı (`sony kulaklık`, BM25F, Türkçe katalog):**
   - `default (0.4/0.3/0.2/0.1)`: `#1 Sony WH-1000XM5 (0,644: title=0,487, brand=0,157)`, `#2 Sony WF-C700N (0,626: title=0,463, brand=0,163)`.
   - `review_heavy (0.2/0.1/0.2/0.5)`: `#1 JBL Tune 520BT (0,540: review=0,347)`, `#2 Samsung Galaxy Buds2 Pro (0,523: review=0,318)`, `#3 Apple AirPods Pro (0,488: review=0,295)`. Yorumlarında *"Sony'den daha ucuz"* veya *"Sony kadar güçlü değil"* ifadeleri geçen rakip markalar, yorum ağırlığı `0,5` yapıldığında gerçek Sony kulaklıkları ilk 3'ten tamamen düşürmüştür.
2. **Yorum bölgesinin yararlı sinyali (`sessiz süpürge`, TF-IDF, Türkçe katalog):**
   - `no_review (0.45/0.33/0.22/0.0)`: Yorumlarında *"biraz gürültülü"* yazan `Dyson V15` (`0,184`), yalnızca yorumunda *"çok sessiz çalışıyor"* geçen `Philips 5000` (`0,184`) ile aynı skoru alıp daha yüksek puanı nedeniyle 2. sıraya çıkmıştır.
   - `default (0.4/0.3/0.2/0.1)`: `Philips 5000` yorum katkısıyla (`review=0,354`) skoru `0,199`'a çıkarak Dyson'ı (`0,163`) geçmiş ve 2. sıraya yükselmiştir.
3. **Parametrik dizin + negatif filtre (`ice maker price:<150 -brand:igloo`, BM25F, 6.494 ürün):**
   - Metin eşleşmesinden gelen **1.412 aday**, `ParametricIndex` (fiyat aralık `bisect` + marka çıkarma) ile **841 adaya** daraltılıp toplam **11,57 ms** içinde sıralanmıştır. İlk 3 sonuç (`EUHOMY $91`, `Zyerch $123`, `COSTWAY $120`) tamamı 150 USD altında, `Igloo` hariç tutulmuş gerçek tezgah üstü buz makineleridir.

---

## 7. Tartışma

### 7.1 Hipotez değerlendirmesi (H1–H6)

| Hipotez | Durum | Deneysel Bulgu |
|---|---|---|
| **H1:** Varsayılan ağırlıklar (`0.4/0.3/0.2/0.1`), eşit ağırlıklara (`0.25×4`) göre daha yüksek nDCG@10 verir. | **Kısmen desteklendi** | `boolean` (`0,8485 > 0,8219`), `bm25` (`0,8259 > 0,8171`) ve `bm25f` (`0,8020 > 0,7517`) için doğrulandı; ancak `tfidf` için fark anlamsızdı (`0,6635` vs `0,6679`, $p=0{,}130$). Öğrenilmiş ağırlıklar (`0.5/0.1/0.1/0.3`) ise TF-IDF'te anlamlı artış sağladı ($p=0{,}0129$). |
| **H2:** Yorum ağırlığı arttıkça ($\ge 0{,}4$) hassasiyet düşer. | **Kısmen desteklendi** | `boolean`, `bm25` ve `bm25f`'te `review_heavy` nDCG@10 ve MAP'ı belirgin düşürdü (BM25F: `0,8020 → 0,7274`); Türkçe nitel örnekte rakip markalar üste çıktı. Buna karşın `tfidf`'te yorumların uzunluk normalizasyonu gürültüyü yumuşattığından `default` ile fark anlamlı değildi ($p=0{,}830$). |
| **H3:** Marka içeren sorgularda marka ağırlığının artışı MRR'ı yükseltir. | **Reddedildi (Amazon'da)** | Amazon başlıkları marka adını zaten içerdiği ve yüksek marka ağırlığı aynı markanın yedek parçalarını öne çıkardığı için `brand_heavy` `navigational` MRR'ı düşürdü (`0,699 → 0,671`; `title_heavy`: `0,765`). |
| **H4:** Özellik/sıfat sorgularında açıklama+yorum ağırlığı yüksek kombinasyonlar daha iyidir. | **Desteklendi** | `attribute` sorgularında `content_heavy` (`0,7675`, MRR `1,0000`) ve `review_heavy` (`0,7263`), `default` (`0,6610`) ve `no_review`'ı (`0,6325`) açıkça geçti. |
| **H5:** TF-IDF / BM25F, Boolean'a göre daha iyi sıralama verir. | **Kısmen desteklendi** | Derin sıralama kalitesinde (MAP) `BM25F` (`0,7225`) ve `BM25` (`0,6804`), `Boolean`'ı (`0,6196`) net biçimde geçti. İlk 10'da (nDCG@10) ise yüksek puanlı cihazları öne alan eşitlik bozucu nedeniyle `Boolean` rekabetçi kaldı; `TF-IDF` kosinüs normalizasyonu uzun açıklamalarda cezalandırıcı davrandığı için geride kaldı. |
| **H6:** Türkçe ilk-5 karakter gövdeleme çekim ekli sorgularda başarımı artırır. | **Desteklendi** | Türkçe katalogda `prefix_len=5/6` MRR'ı `0,944 → 1,000`'a ve nDCG@10'u `0,937 → 0,971`'e çıkardı (İngilizce katalogda ise beklenen biçimde düşüşe yol açtı). |

### 7.2 Geçerlilik tehditleri ve sınırlılıklar

1. **Model tabanlı CTR tahmini:** Gerçek kullanıcı tıklama logu bulunmadığından CTR değerleri PBM simülasyonudur; mutlak değerler değil, varyantlar arası göreli sıralama yorumlanmıştır (Kendall's $\tau$ duyarlılığı ile desteklenmiştir).
2. **Özellik sorgularında düşük yargıcı uyumu ($\kappa = 0{,}37$):** 85 adet `0 vs 2` anlaşmazlığının 83'ü bu grupta toplanmıştır; `attribute` kırılımındaki küçük farklar temkinli okunmalıdır.
3. **Yargıcıya duyarlı skorlayıcı sıralaması:** Alize yargılarında `bm25`, Yusuf yargılarında ve uzlaşıda `boolean` nDCG@10 birincisi olduğundan tek bir skorlayıcıyı tüm durumlar için mutlak kazanan ilan etmek doğru değildir; hız (`18,6 ms`), yedek parça direnci (`18/60`) ve MAP (`0,7225`) birlikte değerlendirildiğinde **BM25F** en dengeli üretim adayıdır.
4. **Kapsam ve örnekleme:** 5-katlı CV ve 286 noktalı ızgara yalnızca `tfidf` üzerinde çalıştırılmıştır; `q11` (`galanz microwave`) için katalogda ilgili ürün bulunmaması tüm modellerde 0 üretmiştir; ilk 10'daki 11.492 kaydın 3'ü havuz dışındadır; Amazon Appliances kataloğundaki %50 cihaz / %50 parça dengesi yapaydır ve stok alanı yalnızca Türkçe örnek katalogda sınanabilmiştir.

---

## 8. Sonuç ve Gelecek Çalışmalar

Bu projede e-ticaret verileri için çok alanlı (zone) ve parametrik arama motoru `zonesearch` sıfırdan tasarlanmış, test edilmiş (`139` birim testi, Python 3.10 ve 3.12 CI) ve 6.494 ürünlük gerçek Amazon Appliances kataloğu üzerinde bilimsel olarak değerlendirilmiştir. Deneyler, sabit varsayılan bölge ağırlıkları yerine sorgu yapısına ve veri dağılımına göre kalibre edilmiş ağırlıkların çapraz doğrulamada nDCG@10'u anlamlı biçimde (`+%9,4`, $p = 0{,}0129$) iyileştirdiğini; `ParametricIndex` ile birleşen **BM25F** mimarisinin ise hem gecikme (`18,6 ms` medyan) hem de MAP (`0,7225`) ve yedek parça gürültüsü direncinde güçlü bir denge kurduğunu ortaya koymuştur.

**Gelecek çalışmalar:**
- **Sorgu niyetine göre dinamik ağırlıklandırma:** Sorgunun marka, ürün tipi veya özellik niyeti taşıdığını sınıflandırıp `ZoneWeights` vektörünü sorgu anında uyarlamak (ör. ürün tipinde `title_heavy`, özellikte `content_heavy`).
- **Öğrenilmiş sıralama (Learning to Rank) ve yoğun gömme (dense retrieval):** BM25F ve bölge skorlarını özellik olarak kullanan hafif bir LTR katmanı ile eşanlamlılık (*"mini fridge"* ↔ *"compact refrigerator"*) yakalayan hibrit arama.
- **Geniş ölçekli Türkçe e-ticaret değerlendirmesi ve üçüncü yargıcı:** Stok alanı ve Türkçe morfolojik gövdeleyici (Zemberek / Snowball-TR) etkisini binlerce Türkçe üründe ve üç yargıcılı Fleiss' $\kappa$ ile ölçmek.

---

## Kaynaklar

1. C. D. Manning, P. Raghavan, H. Schütze. *Introduction to Information Retrieval*. Cambridge University Press, 2008.
2. S. Robertson, H. Zaragoza, M. Taylor. "Simple BM25 Extension to Multiple Weighted Fields". *Proc. ACM CIKM*, 2004.
3. F. Can, S. Koçberber, E. Balçık, C. Kaynak, H. Ç. Öcalan, O. M. Vursavaş. "Information Retrieval on Turkish Texts". *JASIST*, 59(3):407–421, 2008.
4. Y. Hou, J. Li, Z. He, A. Yan, X. Chen, J. McAuley. "Bridging Language and Items for Retrieval and Recommendation". *arXiv:2403.03952*, 2024.
5. K. Järvelin, J. Kekäläinen. "Cumulated Gain-Based Evaluation of IR Techniques". *ACM TOIS*, 20(4):422–446, 2002.
6. A. Chuklin, I. Markov, M. de Rijke. *Click Models for Web Search*. Morgan & Claypool, 2015.
