# Katkı Rehberi

## Kurulum

```bash
git clone https://github.com/50H-Bytes/parametric-search-engine.git
cd parametric-search-engine
python -m venv .venv
.venv\Scripts\activate            # Windows  (Linux/macOS: source .venv/bin/activate)
pip install -e ".[dev,web]"
pytest && ruff check .
```

## İş akışı

1. Görevi bir **issue** olarak aç (ya da mevcut issue'yu kendine ata).
2. `main`'den güncel bir branch aç:
   ```bash
   git switch main && git pull
   git switch -c feat/bm25f-scorer
   ```
3. Küçük, anlamlı commit'ler at. Yeni kod için test yaz.
4. Push et, **Pull Request** aç, açıklamada `Closes #<issue>` yaz.
5. CI (pytest + ruff) yeşil olmalı ve **en az bir ekip arkadaşı** onaylamalı.
6. **Create a merge commit** ile birleştir, branch'i sil. Squash kullanma: herkesin commit'leri `main` geçmişinde ayrı ayrı
   kalmalı ve birbirinin üzerine kurulu branch'ler sorunsuz birleşmeli.

> `main`'e doğrudan push yapılmaz.

### Branch adları

| Önek | Kullanım | Örnek |
|---|---|---|
| `feat/` | Yeni özellik | `feat/bm25f-scorer` |
| `fix/` | Hata düzeltme | `fix/price-parse-comma` |
| `data/` | Veri hazırlama betikleri | `data/amazon-electronics` |
| `exp/` | Deney / analiz | `exp/weight-grid` |
| `docs/` | Doküman / rapor | `docs/report-results` |

### Commit mesajları ([Conventional Commits](https://www.conventionalcommits.org/))

```
feat(scoring): BM25F skorlayıcı eklendi
fix(query): virgüllü fiyat aralığı ayrıştırması düzeltildi
docs(report): deney sonuçları bölümü
test(index): bölge başına df testleri
exp: simplex ızgara sonuçları (adım 0.1)
```

## Kod kuralları

- Python ≥ 3.10, tip ipuçları kullanılır.
- **Kod/tanımlayıcılar İngilizce**, docstring/yorum/dokümanlar Türkçe olabilir.
- `ruff check .` temiz olmalı (`ruff check . --fix` çoğu sorunu düzeltir).
- Çekirdek kütüphaneye (`src/zonesearch/`) yeni **zorunlu** bağımlılık eklemeden önce ekiple konuşun;
  opsiyonel bağımlılıklar `pyproject.toml` içindeki `[project.optional-dependencies]` altına.
- Her yeni skorlayıcı/filtre için `tests/` altında test.

## Veri ve sonuçlar

- Ham/büyük veri (`data/raw/`, `data/processed/`) **commit edilmez** — `.gitignore`'da. Veriyi üreten betik commit edilir.
- `experiments/results/` yerel çıktıdır; rapora girecek tablo/grafikler `docs/report/figures/` altına kopyalanır.
- qrels dosyaları (`data/qrels/`) **commit edilir** — ekibin ortak emeği.
