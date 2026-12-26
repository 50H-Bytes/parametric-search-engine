# Çok Alanlı (Zone / Parametric) E-Ticaret Ürün Arama Motoru

> **Ders:** Akıllı Bilgi Erişim Sistemleri ve Metin Analitiği — Proje 1.2
> **Ekip:** Mert · Yusuf · Alize

Ürün başlığı, marka, açıklama/teknik özellikler ve müşteri yorumları gibi **farklı bölgelere (zone)** sahip
e-ticaret verisinde **ağırlıklı bölge skoru (Weighted Zone Score)** ile arama yapan, fiyat/puan/kategori
gibi **parametrik filtreleri** sorguyla birleştiren bir arama motoru kütüphanesi, CLI + web demo ve
bölge ağırlıklarının etkisini ölçen deney altyapısı.

```
score(q, d) = 0.4·s_title + 0.3·s_brand + 0.2·s_description + 0.1·s_review     (+ parametrik filtreler)
```

## Teslim çıktıları

| Çıktı | Yer | Durum |
|---|---|---|
| Bölgesel arama motoru kütüphanesi | [`src/zonesearch/`](src/zonesearch) | 🟡 temel sürüm hazır |
| CLI | `zonesearch` komutu ([cli.py](src/zonesearch/cli.py)) | 🟡 temel sürüm hazır |
| Web demo | [`app/streamlit_app.py`](app/streamlit_app.py) | 🟡 temel sürüm hazır |
| Deneysel karşılaştırma raporu | [`docs/report/`](docs/report) | 🔴 yapılacak |

## Hızlı başlangıç

```bash
git clone https://github.com/50H-Bytes/parametric-search-engine.git
cd parametric-search-engine

python -m venv .venv
# Windows:  .venv\Scripts\activate      Linux/macOS:  source .venv/bin/activate
pip install -e ".[dev,web]"    # dev, Snowball gövdeleyiciyi de kurar

pytest                       # testler
ruff check .                 # lint
```

### CLI

```bash
# Basit arama + bölge skorlarının dökümü
zonesearch search "sony kulaklık" --explain

# Sorgu içinde parametrik filtre
zonesearch search 'kablosuz kulaklık fiyat:1000-5000 puan:>=4.3 marka:sony marka:jbl'

# Flag ile filtre, farklı ağırlık ve skorlayıcı
zonesearch search "laptop" --max-price 40000 --category Bilgisayar --weights 0.7,0.1,0.1,0.1 --scorer boolean

# Gövdeleme (Türkçe: snowball-tr, İngilizce: snowball-en, ya da ilk N karakter)
zonesearch search "telefon" --stemmer snowball-tr
zonesearch search "telefon" --prefix-len 6

# İndeksi bir kez oluştur, sonraki aramalarda diskten yükle
zonesearch index --data data/processed/appliances.jsonl --out data/processed/appliances.idx.gz
zonesearch search "countertop ice maker price:<150" --index data/processed/appliances.idx.gz

# Etkileşimli mod / indeks istatistikleri
zonesearch repl
zonesearch stats

# Ağırlık kombinasyonu deneyi (sonuçlar experiments/results/)
zonesearch evaluate --scorers boolean tfidf
zonesearch evaluate --grid-step 0.1        # toplamı 1 olan tüm kombinasyonlar
```

### Büyük katalog

Ana katalog (Amazon Reviews 2023, 6.494 ev aleti ve yedek parça) boyutu nedeniyle repoda yoktur. Üretmek için
[scripts/README.md](scripts/README.md) adımlarını izleyin.

### Web demo

```bash
streamlit run app/streamlit_app.py
```

### Kütüphane olarak

```python
from zonesearch import SearchEngine, ZoneWeights, Filters

engine = SearchEngine.from_file("data/sample/products.json")
results = engine.search(
    "kablosuz kulaklık",
    filters=Filters.create(max_price=5000, categories=["Kulaklık"]),
    weights=ZoneWeights(title=0.5, brand=0.3, description=0.1, review=0.1),
    scorer="tfidf",
    top_k=5,
)
for r in results:
    print(f"{r.score:.3f}  {r.product.title}  {r.zone_scores}")
```

## Repo yapısı

```
├── src/zonesearch/          # Kütüphane
│   ├── models.py            #   Zone, Product, SearchResult
│   ├── text.py              #   Türkçe-duyarlı analyzer (lowercase, ASCII katlama, stopword, prefix stemming)
│   ├── stemming.py          #   Opsiyonel Snowball gövdeleyiciler
│   ├── cleaning.py          #   Ham veri temizliği (HTML, kategori, marka, yorum seçimi)
│   ├── loader.py            #   JSON / JSONL / CSV -> Product (alan eşleme)
│   ├── index.py             #   Bölge başına ters indeks
│   ├── parametric.py        #   Fiyat/puan/marka/kategori/stok için parametrik dizin
│   ├── storage.py           #   İndeksi diske kaydetme / yükleme
│   ├── scoring.py           #   ZoneWeights; Boolean, TF-IDF, BM25 ve BM25F skorlayıcıları
│   ├── filters.py           #   Parametrik filtreler (fiyat, puan, kategori, marka)
│   ├── query.py             #   "anahtar:değer" sorgu ayrıştırıcı
│   ├── engine.py            #   SearchEngine (uçtan uca akış)
│   ├── cli.py               #   Komut satırı
│   └── evaluation/          #   Metrikler, tıklama modeli (CTR), qrels, deney koşucusu
├── app/                     # Streamlit web demo
├── scripts/                 # Veri hazırlama ve süre ölçümü
├── data/sample/             # Örnek katalog (28 ürün) + örnek qrels
├── experiments/             # Deney konfigürasyonları ve çıktıları
├── tests/                   # pytest
└── docs/                    # Mimari, teori, veri, deney planı, yol haritası, rapor
```

## Dokümanlar

- [Mimari](docs/ARCHITECTURE.md) — bileşenler, veri akışı, genişletme noktaları
- [Teorik arka plan](docs/THEORY.md) — zone indexing, weighted zone scoring, parametrik arama, CTR modeli
- [Veri](docs/DATA.md) — kanonik şema, aday veri setleri, veri hazırlama
- [Deney planı](docs/EXPERIMENT_PLAN.md) — hipotezler, metrikler, prosedür
- [Yol haritası ve görev dağılımı](docs/ROADMAP.md)
- [Katkı rehberi](CONTRIBUTING.md) — branch, commit, PR kuralları
- [Rapor taslağı](docs/report/RAPOR.md)
