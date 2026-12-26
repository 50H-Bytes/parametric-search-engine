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
| `rating_count` | int | eşitlik bozucu | Puan sayısı |
| `stock` | int | filtre | Stok adedi; bilinmiyorsa boş (Amazon verisinde yok) |
| `extra` | dict | — | Eşlenmeyen kaynak kolonlar burada saklanır |

Desteklenen formatlar: `.json` (liste veya `{"products": [...]}`), `.jsonl`, `.csv`.
Kolon adları farklıysa:

```python
load_products("raw.csv", field_map={"title": "product_name", "reviews": "review_text", "price": "selling_price"})
```

CSV'de `reviews` `|` ile ayrılır; `specs` JSON nesnesi ya da `k=v; k2=v2` olabilir;
fiyatta `1.299,90 TL`, `12.999 TL` ve `$1,299.90` biçimleri desteklenir.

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
Bu öneriye göre hazırlanan katalog §4'tedir; ESCI eşlemesi henüz yapılmadı.

## 4. Ana katalog: Amazon Reviews 2023 — Appliances

Üretim: [`scripts/prepare_amazon2023.py`](../scripts/prepare_amazon2023.py) (indirme adımları
[scripts/README.md](../scripts/README.md)). Electronics kategorisi ~28 GB olduğu için, bütün bölgeleri ve
yorumları içeren ama ~1,2 GB olan Appliances seçildi.

### Eleme (varsayılan ayarlar, `--seed 42`)

| Adım | Ürün |
|---|---:|
| Okunan | 94.327 |
| Geçerli fiyatı yok | −47.593 |
| 5'ten az puan | −10.329 |
| Kategori yok | −524 |
| Marka yok | −42 |
| Başlık yok | −9 |
| Aynı marka + başlıkla yinelenen ilan | −2.054 |
| **Uygun** (3.247 cihaz + 30.529 parça) | **33.776** |
| **Katalog** (3.247 cihaz + 3.247 parça) | **6.494** |

Koşullar başlık → fiyat → puan → marka → kategori sırasıyla denetlenir; ürün ilk takıldığı nedenle sayılır.

### Kurallar

- **Yedek parça oranı ≤ %50** (`--max-parts-share`): Uygun ürünlerin %90'ı parça/aksesuardır. Sınırlanmazsa
  "ice maker" gibi sorgularda ilk sonuçların çoğu parça olur (ölçüm: [rapor §4](report/RAPOR.md#4-veri)). Katalog bu nedenle ham verinin doğal
  dağılımını **yansıtmaz**; raporda belirtilmelidir.
- **Yorumlar:** ürün başına en faydalı 20 yorum (faydalı oy → doğrulanmış alım → yenilik sırasıyla), her biri en
  fazla 500 karakter; 15 karakterden kısa ve yinelenen yorumlar atılır. Toplam 64.181 yorum; 11 ürünün yorumu yok.
- **Kategori ağacı:** `"Üst > Alt > Yaprak"` biçimi; boş ve art arda tekrarlanan seviyeler atılır.
- **Marka:** `Brand` → `Brand Name` → mağaza → `Manufacturer` sırasıyla ilk dolu alan. Yalnızca yazımı farklı
  olanlar (`FRIGIDAIRE`/`Frigidaire`) en sık biçimde birleştirilir.
- **Açıklama:** `features` + `description`, en fazla 3000 karakter. Aramaya katkısı olmayan özellikler (ASIN,
  satış sırası, paket ölçüsü …) atılır.
- **Para birimi** ABD dolarıdır.
- **Stok bilgisi yoktur**; bu katalogda `stok:var` ve `stok:yok` filtreleri hiç sonuç döndürmez.

### Bölge istatistikleri (`zonesearch stats`)

| Bölge | Sözlük boyutu | Ortalama terim |
|---|---:|---:|
| title | 14.051 | 17,03 |
| brand | 2.379 | 1,33 |
| description (+ specs) | 62.598 | 201,80 |
| review | 30.849 | 349,33 |
