# Mimari

## 1. Genel bakış

Sistem dört katmandan oluşur: **veri → indeks → sorgu/sıralama → arayüz**, yanında da bağımsız bir
**değerlendirme** katmanı bulunur. Çekirdek kütüphane yalnızca Python standart kütüphanesini kullanır;
web demo (Streamlit) opsiyonel bağımlılıktır.

```mermaid
flowchart LR
    subgraph Veri
        RAW[(JSON / JSONL / CSV<br/>ürün kataloğu)] --> LOADER[loader.py<br/>alan eşleme]
        LOADER --> P[Product<br/>kanonik şema]
    end

    subgraph İndeks
        P --> AN[text.Analyzer<br/>lower · katlama · stopword · stem]
        AN --> ZI[index.ZoneIndex<br/>title · brand · description · review<br/>ayrı posting listeleri]
        P --> DS[(Doküman deposu<br/>fiyat · puan · kategori · marka)]
    end

    subgraph Sorgu
        Q[/"kablosuz kulaklık fiyat:<5000"/] --> QP[query.parse_query]
        QP -->|metin| AN2[Analyzer]
        QP -->|filtreler| F[filters.Filters]
        AN2 --> CAND[Aday dokümanlar<br/>OR birleşimi]
        ZI --> CAND
        CAND --> F
        DS --> F
        F --> SC[scoring.ZoneScorer<br/>s_i ∈ 0..1 her bölge için]
        SC --> WZS[Weighted Zone Score<br/>Σ g_i · s_i]
        W[ZoneWeights g_i] --> WZS
        WZS --> RANK[Sıralama<br/>skor ↓ · puan ↓ · id]
    end

    RANK --> CLI[CLI]
    RANK --> WEB[Streamlit demo]
    RANK --> EVAL[evaluation<br/>metrikler · PBM CTR · deney]
```

## 2. Bileşenler

| Modül | Sorumluluk | Ana tipler |
|---|---|---|
| `models.py` | Kanonik veri modeli. `Product.zone_text(zone)` bir ürünün her bölgedeki metnini üretir (specs → description). | `Zone`, `Product`, `SearchResult` |
| `text.py` | Türkçe-duyarlı analiz: `İ/I` doğru küçültme, kesme işareti eki atma (`Sony'den → sony`), ASCII katlama (`kulaklık → kulaklik`), stopword, opsiyonel gövdeleme. | `Analyzer` |
| `stemming.py` | Opsiyonel Snowball gövdeleyiciler (`snowball-tr`, `snowball-en`), kelime önbelleği. | `stem`, `STEMMERS` |
| `cleaning.py` | Ham veri temizliği: HTML, kategori ağacı, marka yazımı, yorum seçimi. `scripts/prepare_*.py` kullanır. | `clean_text`, `normalize_category`, `select_reviews` |
| `loader.py` | JSON/JSONL/CSV okuma, kaynak kolonlarını kanonik alanlara eşleme, fiyat (`1.299,90 TL`), specs, yorum ayrıştırma. | `load_products`, `product_from_record` |
| `index.py` | Bölge başına ters indeks: `zone → term → {doc_id: tf}`. df/idf, doküman uzunluğu, lnc normu. | `ZoneIndex` |
| `storage.py` | İndeksi gzip'li JSON olarak kaydetme/yükleme (posting'lerde fark kodlaması). | `save_index`, `load_index` |
| `parametric.py` | Yapılandırılmış alanlar için dizin: fiyat/puanda sıralı liste + ikili arama, marka/kategori/stokta ters harita. | `ParametricIndex` |
| `scoring.py` | Bölge ağırlıkları ve bölge skorlayıcıları. | `ZoneWeights`, `BooleanZoneScorer`, `TfIdfZoneScorer`, `BM25ZoneScorer`, `BM25FScorer`, `ZoneScorer` (Protocol) |
| `filters.py` | Parametrik filtreler: fiyat aralığı, minimum puan, kategori (hiyerarşik), marka. | `Filters` |
| `query.py` | `anahtar:değer` sözdizimini serbest metinden ayırır (Türkçe/İngilizce anahtarlar). | `parse_query`, `ParsedQuery` |
| `engine.py` | Uçtan uca arama akışı (facade). | `SearchEngine` |
| `cli.py` | `search`, `repl`, `index`, `stats`, `evaluate` alt komutları. | — |
| `evaluation/` | P@k, R@k, AP, RR, nDCG; Position-Based Click Model; qrels yükleyici; deney koşucusu ve rapor üretimi. | `PositionBasedModel`, `JudgedQuery`, `RunResult` |

## 3. Tasarım kararları

### 3.1 Bölge başına ayrı sözlük (zone-per-dictionary)
Manning et al. (IR kitabı, Bölüm 6.1) iki yöntem sunar:
1. Her bölge için ayrı sözlük/posting (`title.kulaklik`, `brand.sony` …) — **seçilen**
2. Bölge bilgisini posting içine kodlamak (`kulaklik → [(d1, {title, review}), …]`)

Seçim gerekçesi: bölge-başına df/idf ve doküman uzunluğu (TF-IDF, BM25F için gerekli) doğal olarak elde
edilir; yeni bölge eklemek kolaydır. Bedeli: bir sorgu terimi için `|zones|` sözlük araması yapılır
(4 bölge için ihmal edilebilir).

### 3.2 Bölge skoru [0,1] aralığında
Tüm skorlayıcılar her bölge için `s_i ∈ [0, 1]` döndürür; böylece `Σ g_i · s_i` de `[0, 1]` aralığında
kalır ve ağırlıklar doğrudan "bölgenin önemi" olarak yorumlanabilir. Ağırlıklar her zaman normalize
edilir (`ZoneWeights.normalized()`), kullanıcı `2,1,1,0` gibi oranlar verebilir.

### 3.3 Önce filtre, sonra skor
Parametrik filtreler aday kümeye skorlamadan **önce** uygulanır (gereksiz skor hesabı yapılmaz).
Metin boşsa (yalnızca filtre), filtreyi geçen ürünler puana göre listelenir (kategori gezinme modu).

### 3.4 Teknik özellikler (specs) → description bölgesi
Proje tanımı 4 ağırlık verir (Title/Brand/Description/Review). Specs ayrı bir bölge yapılmak yerine
description'a katıldı. Ayrı bir `SPECS` bölgesi eklemek bir deney seçeneğidir (bkz. §4).

### 3.5 Bağımlılıksız çekirdek
Değerlendirmeyi yapan hocanın/ekip arkadaşının ortamında kurulum sorunu olmaması ve algoritmaların
"kara kutu" kütüphanelerle değil elle yazılmış olması (dersin amacı) için.

### 3.6 Kayıtlı indeks: gzip'li JSON
İndeks `ZoneIndex.save/load` ile saklanır. Pickle, dosya açılırken kod çalıştırabildiği ve Python sürümüne bağlı
olduğu için seçilmedi. Posting listeleri fark kodlamasıyla yazılır (`{3: 2, 7: 1} → [3, 2, 4, 1]`). Analyzer ayarları
da dosyadadır; böylece sorgular her zaman indeksle aynı biçimde işlenir. Parametrik dizin ve global df dosyaya
yazılmaz, yüklerken yeniden kurulur. **`ZoneIndex.add` içinde doldurulan yeni bir yapı eklerseniz
`storage._rebuild_derived` fonksiyonunu da güncelleyin.** Süreler: [rapor §3.1](report/RAPOR.md#31-süre-ölçümleri).

## 4. Genişletme noktaları

| Ne eklenecek | Nasıl |
|---|---|
| Yeni skorlayıcı | `ZoneScorer` protokolünü uygulayan sınıf yaz, `scoring.SCORERS`'a ekle. `index.doc_length` / `avg_doc_length` hazır. |
| Yeni bölge (ör. `SPECS`, `CATEGORY`) | `Zone` enum'a ekle, `Product.zone_text`'i güncelle, `ZoneWeights`'e alan ekle. |
| Yeni filtre (ör. stok, kargo) | `Filters`'a alan + `matches` koşulu, `query._KEY_ALIASES`'e anahtar ekle. |
| Yeni gövdeleyici | `stemming.py` içindeki sözlüğe ekle; ad, indeks dosyasına da yazılır. |
| Öğrenilmiş ağırlıklar (Manning 6.1.2) | `evaluation/` altında qrels'ten `g_i` öğrenen modül; çıktısı `ZoneWeights`. |

## 5. Arama akışı (sıra diyagramı)

```mermaid
sequenceDiagram
    participant U as Kullanıcı
    participant E as SearchEngine
    participant Q as parse_query
    participant I as ZoneIndex
    participant F as Filters
    participant S as ZoneScorer
    U->>E: search("kulaklık fiyat:<2000", weights, scorer)
    E->>Q: ayrıştır
    Q-->>E: text="kulaklık", Filters(max_price=2000)
    E->>I: analyzer(text) → ["kulaklik"]; candidates()
    I-->>E: {d1, d3, d5, ...}
    E->>F: matches(product) her aday için
    F-->>E: {d3, d5}
    E->>S: zone_scores(index, terms, {d3, d5})
    S-->>E: {d3: {title: .8, brand: 0, ...}, ...}
    E->>E: Σ g_i·s_i, sırala, top_k
    E-->>U: [SearchResult, ...]
```
