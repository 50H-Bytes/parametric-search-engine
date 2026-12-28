# Deney Planı

**Araştırma sorusu:** Farklı bölge ağırlığı kombinasyonları (Title/Brand/Description/Review)
arama hassasiyetini (precision, nDCG) ve tahmini kullanıcı tıklama oranını (CTR) nasıl etkiler?

## 1. Hipotezler

- **H1:** Varsayılan ağırlıklar (0.4/0.3/0.2/0.1), eşit ağırlıklara (0.25×4) göre daha yüksek nDCG@10 verir.
- **H2:** Review ağırlığı arttıkça (≥ 0.4) hassasiyet düşer — yorumlar başka ürün/marka adlarını içerir (gürültü).
- **H3:** Marka içeren sorgularda (navigational, ör. "samsung", "sony kulaklık") brand ağırlığının artışı
  MRR'ı yükseltir; genel ürün tipi sorgularında (ör. "kahve makinesi") etkisi azdır.
- **H4:** Sıfat/özellik sorgularında ("sessiz süpürge", "uzun pil ömrü") description+review ağırlığı
  yüksek kombinasyonlar daha iyidir.
- **H5:** TF-IDF bölge skorlayıcısı, Boolean'a göre çok terimli sorgularda daha iyi sıralama verir.
- **H6 (Türkçe):** Gövdeleme (`--prefix-len N` veya `--stemmer snowball-tr`), çekim ekli eşleşmelerde
  ("telefon" ↔ "Cep Telefonu") recall'u artırır. Ön deneme: [§8](#8-ön-deneme-türkçe-gövdeleme).

## 2. Bağımsız değişkenler

| Değişken | Değerler |
|---|---|
| Bölge ağırlıkları | [`experiments/configs/weight_sets.json`](../experiments/configs/weight_sets.json) (8 set) + simplex ızgarası (adım 0.1 → 286 kombinasyon) |
| Skorlayıcı | `boolean`, `boolean-all`, `tfidf`, (eklenirse) `bm25f` |
| Analyzer | katlama açık/kapalı, `prefix_len ∈ {None, 4, 5, 6}`, `stemmer ∈ {None, snowball-tr, snowball-en}` |
| Click modeli | `η ∈ {0.5, 1, 1.5}`, α setleri (iyimser / varsayılan / kötümser) |

## 3. Sorgu kümesi ve alaka yargıları

1. **Sorgu seçimi (≥ 30, tercihen 50):** Üç tipte dengeli dağılım —
   *navigational/marka* ("samsung telefon"), *ürün tipi* ("kahve makinesi"),
   *özellik/sıfat* ("sessiz süpürge"). Bir kısmı parametrik filtreli ("kulaklık fiyat:<2000").
   ESCI kullanılıyorsa sorgular oradan örneklenir.
2. **Havuzlama (pooling):** Her sorgu için tüm sistem varyantlarının ilk 10 sonucunun birleşimi yargılanır.
3. **Derecelendirme:** 0 = alakasız, 1 = kısmen alakalı (aynı tip, farklı marka/özellik), 2 = tam alakalı.
   Yönerge örneklerle yazılır (`docs/report/` altına eklenir).
4. **Çoklu yargıcı:** Her sorgu en az 2 ekip üyesi tarafından bağımsız yargılanır; uyum
   **Cohen's κ** (2 kişi) / **Fleiss' κ** (3 kişi) ile raporlanır; anlaşmazlıklar tartışılarak çözülür.
5. Format: [`data/sample/qrels.json`](../data/sample/qrels.json) ile aynı.

## 4. Metrikler

- Hassasiyet: **P@5, P@10, nDCG@10 (birincil), MRR, MAP**
- Tahmini CTR: **ExpCTR@10, ExpClicks@10** (PBM, bkz. [THEORY.md §5](THEORY.md))
- Sorgu tipine göre kırılım (navigational / tip / özellik)

## 5. Prosedür

```bash
# 1) Hazır ağırlık setleri, iki skorlayıcı
zonesearch evaluate --data data/processed/catalog.jsonl --qrels data/qrels/qrels.json \
    --scorers boolean tfidf --out-dir experiments/results/weight_sets

# 2) Izgara araması (en iyi kombinasyonu bulmak için)
zonesearch evaluate --data ... --qrels ... --grid-step 0.1 --scorers tfidf \
    --out-dir experiments/results/grid

# 3) Stemming ablasyonu
zonesearch evaluate --data ... --qrels ... --prefix-len 5 --out-dir experiments/results/stem5
```

## 6. Analiz

- [ ] Ağırlık seti × skorlayıcı sonuç tablosu
- [ ] Izgara sonuçları: üçgen/ısı haritası (ör. review=0.1 sabitken title-brand düzlemi)
- [ ] En iyi ağırlık setinin varsayılana göre farkı için **eşleştirilmiş istatistiksel test**
      (sorgu başına nDCG üzerinden Wilcoxon signed-rank veya paired t-test, α = 0.05)
- [ ] **Aşırı uyum uyarısı:** Izgarada bulunan en iyi ağırlıklar aynı sorgularda raporlanırsa iyimser
      olur → sorguları %70/%30 ayırıp ağırlığı eğitim kısmında seçin, test kısmında raporlayın
      (veya 5-katlı çapraz doğrulama)
- [ ] CTR duyarlılık analizi: η ve α değişince ağırlık setlerinin sıralaması korunuyor mu?
      (Kendall τ)
- [ ] Nitel analiz: 3–5 sorgu için "neden bu sonuç üstte?" (`--explain` çıktısı)

## 7. Geçerlilik tehditleri (rapora yazılacak)

- CTR gerçek log değil, **model tahmini**dir; mutlak değerler değil, varyantlar arası *göreli* fark yorumlanmalı.
- Yargıcılar aynı zamanda sistemi geliştirenler → önyargı riski; yönerge + çoklu yargıcı ile azaltıldı.
- Küçük sorgu kümesi → istatistiksel güç düşük.
- Örnek veri kasıtlı tuzaklar içerir; sonuçlar gerçek veride tekrar edilmelidir.

## 8. Ön deneme: Türkçe gövdeleme

Örnek katalog (28 ürün, 12 sorgu), varsayılan ağırlıklar, TF-IDF skorlayıcı:

| Yöntem | nDCG@10 | MRR | MAP |
|---|---:|---:|---:|
| Gövdeleme yok | 0,937 | 0,944 | 0,906 |
| İlk 4 karakter | 0,969 | 0,958 | 0,931 |
| İlk 5 karakter | 0,964 | 1,000 | 0,917 |
| İlk 6 karakter | 0,971 | 1,000 | 0,932 |
| Snowball-TR | 0,971 | 1,000 | 0,932 |

- Kazancın neredeyse tamamı tek sorgudan gelir: "apple telefon" (nDCG 0,46 → 0,91). Başlıklardaki
  "Telefon**u**" ancak gövdelemeyle "telefon" sorgusuna eşleşir.
- İlk 5 karakter yönteminin bedeli vardır: "kablo**suz**" ve "kablo**lu**" aynı terime (`kablo`) iner. Bu yüzden
  "kablosuz kulaklık" sorgusu kötüleşir (1,00 → 0,91). İlk 6 karakter bu iki kelimeyi ayırır.
- Snowball-TR tutarsız gövdeler üretebilir: `oyun → oy` ama `oyunlar → oyun`; `telefon → telefo` ama
  `telefonumu → telefon`. Türkçe karaktersiz yazımda da çalışmaz (`kulakligim → kulakligi`).
- Zemberek denenmedi: Java sanal makinesi gerektirir, bu da bağımlılıksız çekirdek kararıyla (ARCHITECTURE §3.5)
  çelişir.

Bu veri küçük ve kasıtlı tuzaklar içerdiği için sonuç kesin değildir. Ana katalog İngilizce olduğundan orada
`snowball-en` karşılaştırılmalıdır.

```bash
zonesearch evaluate --scorers tfidf --prefix-len 6 --out-dir experiments/results/stem6
zonesearch evaluate --scorers tfidf --stemmer snowball-tr --out-dir experiments/results/snowball_tr
```
