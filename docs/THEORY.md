# Teorik Arka Plan

Ana kaynak: C. D. Manning, P. Raghavan, H. Schütze — *Introduction to Information Retrieval*,
Cambridge University Press, 2008. (Bölüm 6.1 "Parametric and zone indexes", 6.2–6.4 tf-idf ve vektör uzayı)

## 1. Parametrik ve bölgesel indeksleme

Bir doküman yalnızca düz metin değildir; **meta veri** içerir.

- **Alan (field / parametric):** Değer kümesi sınırlı, yapılandırılmış veri — fiyat, puan, kategori,
  marka. Sorgu bu alanlarda *filtre* gibi çalışır (`fiyat ≤ 5000`, `kategori = Kulaklık`).
  Sayısal alanlar için aralık sorguları B-ağacı benzeri yapılarla verimli yapılır; bizim ölçeğimizde
  doğrusal tarama yeterlidir.
- **Bölge (zone):** Serbest metin içeren alan — başlık, açıklama, yorumlar. Her bölge için ayrı bir
  ters indeks tutulur; böylece "başlığında *kulaklık* geçen" gibi sorgular yapılabilir.

Bu projede: **bölgeler** = `title`, `brand`, `description` (+ teknik özellikler), `review`;
**parametrik alanlar** = `price`, `rating`, `category`, `brand`.
(Marka hem bölgedir — skora katkı — hem de filtredir — `marka:sony`.)

## 2. Weighted Zone Scoring (ağırlıklı bölge skoru)

`ℓ` bölge, her bölgeye `g_i ∈ [0,1]` ağırlığı, `Σ g_i = 1`. `s_i(q,d)` sorgunun `d` dokümanının `i.`
bölgesiyle eşleşme skoru olsun. Ağırlıklı bölge skoru:

$$ \text{score}(q,d) = \sum_{i=1}^{\ell} g_i \cdot s_i(q,d) $$

Projede verilen ağırlıklar: **Title = 0.4, Brand = 0.3, Description = 0.2, Review = 0.1**.

**Örnek** (Boolean, `s_i ∈ {0,1}`): Sorgu `sony`.
- Sony WH-1000XM5 → title ✓, brand ✓ → 0.4 + 0.3 = **0.7**
- JBL Tune 520BT (yorumda "Sony'den daha ucuz") → review ✓ → **0.1**

Bu, bölge ağırlığının neden önemli olduğunu gösterir: düz (bölgesiz) bir indekste iki ürün de "sony"
içerdiği için benzer skor alabilirdi.

### 2.1 `s_i` için kullanılan skorlayıcılar

| Skorlayıcı | Tanım | Not |
|---|---|---|
| `boolean-all` | `s_i = 1` ⇔ tüm sorgu terimleri bölgede geçiyor | Ders kitabındaki klasik tanım |
| `boolean` (fraction) | `s_i = |q ∩ zone_i| / |q|` | Çok terimli sorgularda daha yumuşak |
| `boolean-any` | `s_i = 1` ⇔ en az bir terim geçiyor | |
| `tfidf` | Bölge içinde **lnc.ltc** kosinüs benzerliği | `s_i ∈ [0,1]`, terim sıklığı ve nadirliği hesaba katılır |

**lnc.ltc** (SMART gösterimi):
- Doküman: `w_{t,d} = 1 + log10(tf_{t,d})`, idf yok, kosinüs normalizasyonu
- Sorgu: `w_{t,q} = (1 + log10(tf_{t,q})) · log10(N / df_{t,i})`, kosinüs normalizasyonu
- `s_i(q,d) = Σ_t ŵ_{t,q} · ŵ_{t,d}` (idf **bölge bazında** hesaplanır: `df_{t,i}`)

### 2.2 Ağırlıkların öğrenilmesi (Manning 6.1.2) — opsiyonel genişletme
Alaka yargılı eğitim örnekleri `(q, d, r)` verildiğinde, Boolean `s_i` ile iki bölgeli durumda
`g` kapalı formda bulunabilir; genel durumda ızgara araması / doğrusal regresyon / lojistik regresyon
kullanılabilir. Projede `zonesearch evaluate --grid-step 0.1` simplex üzerinde ızgara araması yapar.

### 2.3 BM25F — opsiyonel genişletme
Bölge skorlarını ayrı ayrı normalize edip toplamak yerine, terim sıklıklarını bölge ağırlıklarıyla
birleştirip tek bir BM25 doygunluk fonksiyonundan geçirir (Robertson et al., 2004). Bölge-bazlı uzunluk
normalizasyonu içerir. Weighted zone score ile karşılaştırmak iyi bir deney olur.

## 3. Parametrik arama + sorgu birleştirme

Sorgu = serbest metin ⊕ parametrik kısıtlar. Uygulamada:

```
candidates = ⋃_t ⋃_i postings_i(t)            # metin eşleşmesi (OR)
filtered   = {d ∈ candidates | φ(d)}           # φ: fiyat ∈ [a,b] ∧ puan ≥ r ∧ kategori ∈ C ∧ marka ∈ B
ranked     = sort(filtered, by = score(q,d))
```

Kısıtlar **konjonktif** (VE) birleşir; aynı alandaki çoklu değerler (ör. iki marka) **disjonktif** (VEYA).

## 4. Değerlendirme metrikleri

| Metrik | Tanım |
|---|---|
| P@k | İlk k sonuçtaki alakalı oranı |
| R@k | Tüm alakalılardan ilk k'da bulunan oranı |
| AP / MAP | Her alakalı dokümanın bulunduğu sıradaki precision'ların ortalaması / sorgular üzerinden ortalama |
| RR / MRR | İlk alakalı sonucun sırasının tersi |
| nDCG@k | `DCG@k = Σ (2^{rel_r} − 1) / log2(r+1)`, ideal sıralamaya göre normalize; dereceli alaka (0/1/2) |

## 5. Tahmini CTR: Position-Based Click Model (PBM)

Gerçek kullanıcı logumuz olmadığından CTR, alaka yargılarından bir **tıklama modeli** ile tahmin edilir
(Chuklin, Markov, de Rijke — *Click Models for Web Search*, 2015).

PBM varsayımı: kullanıcı `r.` sıradaki sonucu `γ_r` olasılıkla **inceler**, incelediği sonucu
`α_d` olasılıkla **çekici bulup tıklar**; iki olay bağımsızdır.

$$ P(C_r = 1) = \gamma_r \cdot \alpha_{d_r}, \qquad \gamma_r = \frac{1}{r^{\eta}}, \qquad \alpha = \{0: 0.05,\ 1: 0.4,\ 2: 0.85\} $$

- **ExpCTR@k** (sorgu düzeyinde CTR — en az bir tık olasılığı): `1 − Π_{r≤k} (1 − P(C_r=1))`
- **ExpClicks@k** (beklenen tıklama sayısı): `Σ_{r≤k} P(C_r=1)`

`η` ve `α` varsayımdır; raporda **duyarlılık analizi** (farklı η/α ile sıralamanın değişip değişmediği)
yapılmalıdır. Alternatif: Cascade Model (`P(C_r) = α_r · Π_{j<r}(1 − α_j)`).

## Kaynaklar

1. Manning, Raghavan, Schütze. *Introduction to Information Retrieval*, 2008 — Böl. 6.
2. Robertson, Zaragoza, Taylor. "Simple BM25 Extension to Multiple Weighted Fields", CIKM 2004.
3. Chuklin, Markov, de Rijke. *Click Models for Web Search*, Morgan & Claypool, 2015.
4. Craswell, Zoeter, Taylor, Ramsey. "An Experimental Comparison of Click Position-Bias Models", WSDM 2008.
5. Järvelin, Kekäläinen. "Cumulated Gain-Based Evaluation of IR Techniques", ACM TOIS 2002.
6. Can, Koçberber, et al. "Information Retrieval on Turkish Texts", JASIST 2008 — (F5 prefix stemming).
