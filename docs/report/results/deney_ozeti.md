# Deney Özeti (`tfidf`)

## k-Katlı Çapraz Doğrulamalı Izgara Araması
- **k-fold test ortalama nDCG@10:** `0.7260`
- **Varsayılan (0.4/0.3/0.2/0.1) nDCG@10:** `0.6635`
- **Wilcoxon p-değeri:** `0.0129`
- **Paired t-test p-değeri:** `0.0189`

## İkili İstatistiksel Karşılaştırmalar (nDCG@10)
| Karşılaştırma | Ortalama Fark | Wilcoxon p | Paired t p | Anlamlı (α=0.05) |
|---|---:|---:|---:|:---:|
| `default_vs_uniform` | -0.0044 | 0.1301 | 0.8109 | Hayır |
| `default_vs_review_heavy` | -0.0198 | 0.8297 | 0.4552 | Hayır |
| `default_vs_title_heavy` | -0.0613 | 0.0543 | 0.0358 | Hayır |
| `default_vs_brand_heavy` | +0.0638 | 0.0154 | 0.0508 | Evet |
| `default_vs_content_heavy` | -0.0256 | 0.9018 | 0.3918 | Hayır |

## CTR Duyarlılık Analizi (Kendall's τ)
| η | α senaryosu | Kendall's τ | En iyi ağırlık seti |
|---:|---|---:|---|
| 0.5 | pessimistic | 0.7857 | title_heavy |
| 0.5 | default | 0.5714 | review_heavy |
| 0.5 | optimistic | 0.4286 | review_heavy |
| 1 | pessimistic | 1.0000 | title_heavy |
| 1 | default | 1.0000 | title_heavy |
| 1 | optimistic | 0.9286 | title_heavy |
| 1.5 | pessimistic | 0.9286 | title_heavy |
| 1.5 | default | 0.9286 | title_heavy |
| 1.5 | optimistic | 1.0000 | title_heavy |

## Prefix-Stemming Ablasyonu
| prefix_len | P@5 | nDCG@10 | MRR | MAP | ExpCTR@10 | ExpClicks@10 |
|---|---:|---:|---:|---:|---:|---:|
| None | 0.744 | 0.663 | 0.858 | 0.602 | 0.785 | 1.585 |
| 4 | 0.500 | 0.443 | 0.696 | 0.482 | 0.645 | 1.087 |
| 5 | 0.611 | 0.582 | 0.788 | 0.548 | 0.743 | 1.377 |
| 6 | 0.683 | 0.618 | 0.802 | 0.573 | 0.754 | 1.460 |
