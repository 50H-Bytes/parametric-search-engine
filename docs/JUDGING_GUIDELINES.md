# Alaka Yargı Yönergesi (Relevance Judging Guidelines)

Bu yönerge, **Amazon Reviews 2023 (Appliances)** kataloğu ve örnek Türkçe katalog üzerinde yapılacak alaka
yargılarının (qrels) ekip üyeleri (Mert, Yusuf, Alize) arasında tutarlı olması için hazırlanmıştır.

## 1. Derecelendirme Ölçeği (0 / 1 / 2)

Her `(sorgu, ürün)` çifti için aşağıdaki üç dereceden biri verilir:

| Derece | Etiket | Tanım |
|---:|---|---|
| **2** | **Tam alakalı** | Ürün, kullanıcının sorgudaki **tüm temel niyetini** doğrudan karşılar (doğru ürün tipi, varsa doğru marka ve istenen özellik). Kullanıcı bu sonucu ilk sıralarda görmeyi bekler. |
| **1** | **Kısmen alakalı** | Ürün, sorgunun niyetiyle **ilişkili** ama eksiktir: aynı ürün tipi fakat farklı marka, istenen özellik belirsiz/eksik ya da doğrudan cihaz yerine o cihaza ait uyumlu yedek parça/aksesuar. |
| **0** | **Alakasız** | Farklı bir ürün kategorisi, tamamen başka bir cihazın yedek parçası ya da yalnızca müşteri yorumunda/açıklamasında rastgele kelime eşleşmesi nedeniyle gelen ürün. |

> **Temel kural:** Bir ürünün yalnızca yorumlarında başka bir marka veya ürün adının geçmesi (örn. *"Samsung buzdolabım bozulunca bunu aldım"*) o ürünü ilgili marka için **alakalı yapmaz** (`0`).

---

## 2. Sorgu Tipine Göre Karar Kuralları ve Örnekler

### 2.1 Marka / Navigational Sorgular (ör. `frigidaire ice maker`, `ge water filter`)

- **2 (Tam alakalı):** İstenen markanın, istenen ürün tipindeki ürünü.
  - *Örnek:* Sorgu `frigidaire ice maker` → *Frigidaire EFIC108 Countertop Ice Maker* → **2**
- **1 (Kısmen alakalı):**
  - Doğru ürün tipi ama **farklı marka** (örn. *Igloo Countertop Ice Maker*) → **1**
  - Doğru marka ama **yedek parça/aksesuar** (örn. *Frigidaire Ice Maker Replacement Tray* veya *Frigidaire Water Filter*) → **1**
- **0 (Alakasız):** Hem farklı marka hem farklı ürün, ya da başka bir markanın ilgisiz parçası.
  - *Örnek:* Sorgu `frigidaire ice maker` → *Whirlpool Dryer Lint Screen* → **0**

### 2.2 Ürün Tipi Sorguları (ör. `ice maker`, `portable washing machine`, `range hood`)

> **Amazon Appliances için kritik kural (Cihaz vs. Yedek Parça):**
> Katalogda ürünlerin yaklaşık yarısı yedek parça ve aksesuardır. Kullanıcı genel bir cihaz aradığında
> (ör. `dishwasher`, `ice maker`, `range hood`) esas olarak **cihazın kendisini** aramaktadır.

- **2 (Tam alakalı):** Doğrudan sorgudaki cihazın kendisi.
  - *Örnek:* Sorgu `range hood` → *Broan-NuTone 30-Inch Under-Cabinet Range Hood* → **2**
- **1 (Kısmen alakalı):**
  - Çok yakın alternatif ürün tipi (ör. `mini refrigerator` için *Beverage Cooler*) → **1**
  - Sorgudaki cihaz için doğrudan temel aksesuar/yedek parça (ör. `range hood` için *Range Hood Charcoal Filter*) → **1**
- **0 (Alakasız):** Başka bir cihaz veya alakasız parça (ör. `range hood` için *Microwave Door Handle*) → **0**

### 2.3 Özellik / Sıfat Sorguları (ör. `quiet dishwasher`, `fast nugget ice maker`, `compact apartment washer`)

- **2 (Tam alakalı):** Doğru ürün tipi **ve** istenen özellik başlık, açıklama veya yorumlarda açıkça destekleniyor.
  - *Örnek:* Sorgu `quiet dishwasher` → *Bosch 300 Series Dishwasher (44 dBA Quiet Operation)* → **2**
- **1 (Kısmen alakalı):** Doğru ürün tipi ama istenen özellik belirtilmemiş veya zayıf (ör. normal bir bulaşık makinesi, sessizlik vurgusu yok) → **1**
- **0 (Alakasız):** Yanlış ürün tipi (ör. yalnızca "quiet" kelimesi geçen bir aspiratör veya buzdolabı fan motoru) → **0**

### 2.4 Parametrik Filtreli Sorgular (ör. `ice maker` + `max_price: 150, exclude_brands: ["igloo"]`)

- Yargılama sırasında ürünün **metin alakasının yanında filtre koşulunu da sağlayıp sağlamadığı** kontrol edilir:
  - Filtreyi **ihlal eden** bir ürün (ör. fiyatı 180 USD veya markası Igloo) sonuçlarda görünse dahi **0** verilir.
  - Filtreyi **sağlayan** ürünler yukarıdaki 2.1–2.3 kurallarına göre `0 / 1 / 2` olarak derecelendirilir.

---

## 3. Havuzlama (Pooling) ve Çoklu Yargıcı Süreci

1. **Havuz oluşturma:** Her sorgu için `boolean`, `tfidf`, `bm25` ve `bm25f` skorlayıcılarının farklı ağırlık
   setlerindeki ilk **10** sonuçlarının birleşimi alınır. Ürünler yargıcıya **karışık sırada (kör)** gösterilir;
   hangi skorlayıcının hangi ürünü üstte çıkardığı gizlenir.
2. **Bağımsız yargılama:** Her sorgu en az **2 ekip üyesi** (tercihen 3 üye: Mert, Yusuf, Alize) tarafından
   birbirinden bağımsız olarak yargılanır (`streamlit run app/judge_app.py`).
   - Her yargıcı kendi dosyasını `data/qrels/qrels_<isim>.json` olarak kaydeder.
3. **Uyum ölçümü (Görev 3.4):**
   - İki yargıcı için **Cohen's κ** (ağırlıksız ve kuadratik ağırlıklı), üç yargıcı için **Fleiss' κ** hesaplanır.
   - Hedef uyum eşiği: `κ ≥ 0.60` (substantial agreement).
4. **Anlaşmazlık çözümü:**
   - Yargıcıların farklı puan verdiği çiftler (özellikle `0` vs `2` farkları) ekip toplantısında birlikte gözden
     geçirilip uzlaşı sağlanır; `1` puanlık küçük farklarda uzlaşı veya medyan kuralı uygulanır.
   - Nihai dosya `data/qrels/qrels_appliances.json` olarak commit edilir.
