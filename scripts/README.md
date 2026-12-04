# scripts/

Veri indirme/hazırlama betikleri. Her kaynak için bir betik:

```
python scripts/prepare_<kaynak>.py --input data/raw/<kaynak>/ --output data/processed/<kaynak>.jsonl --sample 10000
```

Çıktı, kanonik şemada JSONL olmalıdır (bkz. [docs/DATA.md](../docs/DATA.md)) ve doğrudan
`zonesearch --data data/processed/<kaynak>.jsonl` ile kullanılabilmelidir.
