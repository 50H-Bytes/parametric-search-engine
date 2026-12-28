# scripts/

| Betik | Görev |
|---|---|
| `prepare_amazon2023.py` | Amazon Reviews 2023 kategorisini temizler, örnekler ve kanonik JSONL'e çevirir |
| `benchmark.py` | İndeksleme, kaydetme/yükleme ve sorgu sürelerini ölçer (~1 dk) |

## Amazon Reviews 2023 (Appliances)

1. [Veri setinin sayfasından](https://huggingface.co/datasets/McAuley-Lab/Amazon-Reviews-2023) şu iki dosyayı
   `data/raw/amazon2023/` altına indirin (toplam ~1,2 GB, git'e girmez):
   - `raw/meta_categories/meta_Appliances.jsonl`
   - `raw/review_categories/Appliances.jsonl`
2. Kataloğu üretin (~25 sn):

   ```bash
   python scripts/prepare_amazon2023.py
   ```

3. Kullanın:

   ```bash
   zonesearch search "countertop ice maker price:<150" --data data/processed/appliances.jsonl
   ```

Aynı girdi ve aynı `--seed` ile herkes birebir aynı kataloğu elde eder; bu yüzden qrels'teki ürün
kimlikleri ekipçe paylaşılabilir. Temizlik kuralları: [docs/DATA.md](../docs/DATA.md) §4.
