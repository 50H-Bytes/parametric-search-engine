# Veri

## 1. Kanonik ürün şeması

Tüm kaynaklar `loader.py` ile bu şemaya dönüştürülür ([models.Product](../src/zonesearch/models.py)):

| Alan | Tip | Rol | Açıklama |
|---|---|---|---|
| `id` | str | anahtar | Benzersiz ürün kimliği |
| `title` | str | **zone: title** | Ürün başlığı |
| `brand` | str | **zone: brand** + filtre | Marka |
| `description` | str | **zone: description** | Serbest açıklama |
| `specs` | dict[str,str] | **zone: description**'a eklenir | Teknik özellikler (`{"RAM": "16 GB"}`) |
| `reviews` | list[str] | **zone: review** | Müşteri yorumları |
| `category` | str | filtre | Hiyerarşik: `"Elektronik > Kulaklık"` |
| `price` | float | filtre | TL (ya da veri setinin para birimi) |
| `rating` | float | filtre + eşitlik bozucu | 0–5 ortalama puan |
| `rating_count` | int | (ileride) | Puan sayısı |
| `extra` | dict | — | Eşlenmeyen kaynak kolonlar burada saklanır |

Desteklenen formatlar: `.json` (liste veya `{"products": [...]}`), `.jsonl`, `.csv`.
Kolon adları farklıysa:

```python
load_products("raw.csv", field_map={"title": "product_name", "reviews": "review_text", "price": "selling_price"})
```

CSV'de `reviews` `|` ile ayrılır; `specs` JSON nesnesi ya da `k=v; k2=v2` olabilir;
fiyatta `1.299,90 TL` gibi Türkçe biçim desteklenir.

## 2. Örnek veri (`data/sample/`)

- `products.json` — 28 elle yazılmış Türkçe ürün (elektronik, ev, spor). Bölge ağırlıklarının etkisini
  göstermek için kasıtlı **tuzaklar** içerir:
  - `p003` JBL kulaklık — yorumlarında "Sony" geçiyor (review zone gürültüsü)
  - `p006` kablolu kulaklık — açıklamada "Sony alternatifi" (description gürültüsü)
  - `p010` telefon kılıfı — başlıkta "Apple iPhone" var ama telefon değil (title tuzağı)
  - `p012` ofis laptopu — yorumda "oyun için uygun değil"
  - `p022` süpürge — "sessiz" yalnızca yorumda geçiyor (review zone *yararlı* sinyal)
- `qrels.json` — 12 sorgu için **örnek** alaka yargıları. Sadece pipeline'ı test etmek içindir;
  rapordaki deney için gerçek veri setinde yeniden oluşturulmalıdır (bkz. [EXPERIMENT_PLAN.md](EXPERIMENT_PLAN.md)).

## 3. Gerçek veri seti adayları

> ⚠️ Lisans/kullanım koşulları ve indirme bağlantıları seçimden önce **ekipçe doğrulanmalı**.
> Büyük ham dosyalar repoya **commit edilmez** (`data/raw/` git'te yok sayılır); indirme/hazırlama
> adımları `scripts/` altında betik olarak tutulmalıdır.

| Aday | Dil | Bölgeler | Parametrik | Artı | Eksi |
|---|---|---|---|---|---|
| **Amazon Reviews 2023** (McAuley Lab) — bir kategori alt kümesi (ör. Electronics) | EN | title, store/brand, description, features, reviews | price, average_rating, categories | Tüm bölgeler + yorumlar tek kaynakta | Çok büyük; örnekleme gerekir |
| **Amazon Shopping Queries (ESCI)** (KDD Cup 2022) | EN (+ES, JA) | title, description, bullet points, brand | — | **Gerçek sorgular ve alaka etiketleri** (E/S/C/I) → qrels hazır | Fiyat/puan/yorum yok |
| Flipkart ürün örneklemi (Kaggle) | EN | title, brand, description | price, rating, kategori ağacı | Küçük, kolay | Yorum yok |
| Türkçe ürün yorumu veri setleri (HuggingFace/Kaggle) | TR | reviews | — | Türkçe | Ürün metadatası genelde yok; eşleme gerekir |
| Kendi topladığımız küçük Türkçe katalog | TR | hepsi | hepsi | Tam kontrol | Kazıma (scraping) sitelerin kullanım koşullarına takılabilir; elle küratörlük zaman alır |

**Öneri:** Katalog + yorumlar için *Amazon Reviews 2023*'ten tek kategori (5–20 bin ürün); deney için
ESCI'den aynı alandaki sorguları alıp ESCI etiketlerini `E=2, S=1, C/I=0` olarak qrels'e çevirmek,
eksik kalan sorgulara ekipçe elle yargı eklemek. Türkçe demo için `data/sample` kullanılmaya devam eder.
Karar [ROADMAP.md](ROADMAP.md) "Açık kararlar" bölümünde.

## 4. Veri hazırlama kontrol listesi

- [ ] Ham veri `data/raw/<kaynak>/` altına indirildi (git'e girmez)
- [ ] `scripts/prepare_<kaynak>.py` — örnekleme, temizleme, kanonik JSONL'e dönüştürme → `data/processed/`
- [ ] Yinelenen id / boş başlık / geçersiz fiyat temizlendi
- [ ] Ürün başına yorum sayısı sınırlandı (ör. en faydalı 20 yorum) — review bölgesinin boyutu diğerlerini ezmesin
- [ ] `zonesearch stats --data data/processed/...` çıktısı rapora eklendi (bölge başına sözlük boyutu, ortalama uzunluk)
