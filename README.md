# Çok Alanlı (Zone / Parametric) E-Ticaret Ürün Arama Motoru

E-ticaret ürünlerini başlık, marka, açıklama ve müşteri yorumu bölgelerine ayırarak indeksler ve sonuçları bölge ağırlıklarına göre (0.4 / 0.3 / 0.2 / 0.1) sıralar. Böylece aranan kelimenin başlıkta geçmesiyle bir yorumda geçmesi aynı değeri taşımaz. Boolean, TF-IDF, BM25 ve BM25F skorlayıcılarını, fiyat/puan/kategori/marka/stok filtrelerini, komut satırı ve web arayüzünü ve ağırlıkların arama başarısına etkisini ölçen bir deney altyapısını içerir.

**Ders:** Akıllı Bilgi Erişim Sistemleri ve Metin Analitiği (Proje 1.2)
**GitHub Deposu:** https://github.com/50H-Bytes/parametric-search-engine

## Ekip Üyeleri

| Öğrenci Numarası | Ad ve Soyad |
|---|---|
| `2309111104` | Yusuf Çetintürk |
| `2309111108` | Mert Erkoç |
| `2309111095` | Alize Ayvazoğlu |

## Ön Koşullar

- **Python:** `3.10` veya üzeri
- **Git:** Depoyu klonlamak için kurulu olmalıdır
- **Ek Sistem Bağımlılıkları:** Yok

## Kurulum

1. Depoyu klonlayın ve proje dizinine girin:
   ```bash
   git clone https://github.com/50H-Bytes/parametric-search-engine.git
   cd parametric-search-engine
   ```

2. Sanal ortam oluşturun ve aktifleştirin:
   ```bash
   python -m venv .venv
   ```
   - **Linux / macOS:**
     ```bash
     source .venv/bin/activate
     ```
   - **Windows (PowerShell):**
     ```bash
     .venv\Scripts\Activate.ps1
     ```

3. Gerekli Python paketlerini yükleyin:
   ```bash
   python -m pip install --upgrade pip
   pip install -r requirements.txt
   ```

4. Ortam değişkeni ayarlamanız gerekmez; proje API anahtarı kullanmaz.

## Veri ve Model Hazırlığı

**Örnek veri repoda hazırdır.** `data/sample/` klasöründeki 28 Türkçe ürünle proje, ek bir indirme yapılmadan çalışır. Eğitilmiş model kullanılmaz.

**Büyük katalog (isteğe bağlı):** 6.494 ürünlük katalog, boyutu nedeniyle repoda yoktur. Üretmek için:

1. [Amazon Reviews 2023](https://huggingface.co/datasets/McAuley-Lab/Amazon-Reviews-2023) sayfasından şu iki dosyayı (toplam ~1,2 GB) `data/raw/amazon2023/` klasörüne indirin:
   - `raw/meta_categories/meta_Appliances.jsonl`
   - `raw/review_categories/Appliances.jsonl`
2. Hazırlama betiğini çalıştırın. Çıktı `data/processed/appliances.jsonl` dosyasına yazılır:
   ```bash
   python scripts/prepare_amazon2023.py
   ```

## Çalıştırma

**Web arayüzünü** başlatmak için:

```bash
streamlit run app/streamlit_app.py
```

Beklenen çıktı:
- Arayüz tarayıcıda `http://localhost:8501` adresinde açılır ve "sony kulaklık" sorgusunun sonuçlarını gösterir.

**Komut satırından** arama yapmak için:

```bash
zonesearch search "sony kulaklık fiyat:<5000" --explain -k 2
```

Beklenen çıktı (sondaki süre bilgisayara göre değişir):

```text
 #    skor  id         fiyat puan  stok  başlık [marka]
 1   0.491  p002       3,499  4.4    42  Sony WF-C700N Kablosuz Kulak İçi Bluetooth Kulaklık [Sony]
                 ↳ title=0.477  brand=1.000  description=0.000  review=0.000
 2   0.110  p005       1,199  4.2    90  Xiaomi Redmi Buds 5 Kablosuz Kulaklık [Xiaomi]
                 ↳ title=0.190  brand=0.000  description=0.171  review=0.000

[tfidf] 2 sonuç (aday: 7, filtre sonrası: 4) · 0.259 ms
```

Diğer komutlar:

```bash
# Filtreler: marka, hariç tutma, fiyat aralığı, en az puan, stok
zonesearch search "kablosuz kulaklık -marka:jbl fiyat:1000-5000 puan:>=4.3 stok:var"

# Farklı bölge ağırlıkları (başlık, marka, açıklama, yorum) ve skorlayıcı
zonesearch search "sessiz süpürge" --weights 0.2,0.1,0.2,0.5 --scorer bm25f

# Bölge ağırlıklarını karşılaştıran deney; tablo experiments/results/ klasörüne yazılır
zonesearch evaluate

# Büyük katalogda arama (hazırlandıysa)
zonesearch search "countertop ice maker price:<150" --data data/processed/appliances.jsonl
```

Testleri çalıştırmak için:

```bash
pip install -e ".[dev]"
pytest
```

## Proje Yapısı

```text
parametric-search-engine/
├── README.md
├── CONTRIBUTING.md          # Ekip çalışma kuralları
├── requirements.txt
├── pyproject.toml           # Paket tanımı ve bağımlılıklar
├── .gitignore
├── app/
│   ├── streamlit_app.py     # Web arayüzü (arama, A/B karşılaştırma, deney)
│   └── judge_app.py         # Alaka yargılama (qrels) ve uyum (κ) aracı
├── data/
│   ├── sample/              # Örnek katalog ve alaka yargıları
│   ├── qrels/               # Sorgu kümesi, kör havuz ve alaka yargıları
│   ├── raw/                 # İndirilen ham veri (repoya eklenmez)
│   └── processed/           # Üretilen katalog (repoya eklenmez)
├── docs/                    # Mimari, teori, veri, deney planı ve yol haritası
│   └── report/
│       ├── RAPOR.md         # Tamamlanmış teknik proje raporu
│       ├── figures/         # Deney grafikleri (PNG)
│       └── results/         # Deney tabloları ve istatistik çıktıları (CSV/JSON)
├── experiments/             # Ağırlık setleri ve deney çıktıları
├── scripts/                 # Veri hazırlama ve süre ölçümü
├── src/zonesearch/
│   ├── loader.py            # JSON / JSONL / CSV okuma
│   ├── cleaning.py          # Ham veri temizliği
│   ├── models.py            # Ürün ve sonuç veri modelleri
│   ├── text.py              # Türkçe metin işleme
│   ├── stemming.py          # Gövdeleme
│   ├── index.py             # Bölgesel ters indeks
│   ├── parametric.py        # Fiyat, puan, marka, kategori ve stok dizini
│   ├── storage.py           # İndeksi diske kaydetme ve yükleme
│   ├── scoring.py           # Bölge ağırlıkları ve skorlayıcılar
│   ├── filters.py           # Filtre tanımları
│   ├── query.py             # Sorgu ayrıştırma
│   ├── engine.py            # Arama akışı
│   ├── cli.py               # Komut satırı arayüzü
│   └── evaluation/          # Metrikler, tıklama modeli ve deneyler
└── tests/                   # Birim testleri
```

Ayrıntılı belgeler: [Mimari](docs/ARCHITECTURE.md) · [Teori](docs/THEORY.md) · [Veri](docs/DATA.md) · [Deney planı](docs/EXPERIMENT_PLAN.md) · [Rapor](docs/report/RAPOR.md)
