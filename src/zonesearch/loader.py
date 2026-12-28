"""JSON / JSONL / CSV ürün kataloglarını kanonik `Product` şemasına dönüştürür.

Kaynak verideki kolon adları farklıysa `field_map` ile eşleyin::

    load_products("amazon.csv", field_map={"title": "product_name", "reviews": "review_text"})

CSV notları:
    * `reviews` kolonu '|' ile ayrılmış yorumlar içerebilir.
    * `specs` kolonu JSON nesnesi ('{"RAM": "16 GB"}') ya da 'RAM=16 GB; SSD=512 GB' olabilir.
"""

from __future__ import annotations

import csv
import json
import re
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from zonesearch.models import Product

CANONICAL_FIELDS = (
    "id", "title", "brand", "category", "price", "rating",
    "rating_count", "stock", "description", "specs", "reviews",
)


def _to_stock(value: Any) -> int | None:
    if value is None or value == "":
        return None
    if isinstance(value, bool):
        return 1 if value else 0
    if isinstance(value, (int, float)):
        return max(0, int(value))
    s = str(value).strip().lower()
    if s in {"true", "var", "evet", "yes", "in_stock"}:
        return 1
    if s in {"false", "yok", "hayir", "hayır", "no", "out_of_stock"}:
        return 0
    num = _to_float(s)
    return max(0, int(num)) if num is not None else None


def _to_float(value: Any) -> float | None:
    if value is None or value == "":
        return None
    if isinstance(value, (int, float)):
        return float(value)
    s = re.sub(r"[^\d,.\-]", "", str(value)).replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return None


def _to_price(value: Any) -> float | None:
    """Türkçe ('1.299,90 TL') ve İngilizce ('$1,299.90') fiyat biçimlerini okur.

    İki ayraç da varsa sondaki ondalıktır. Tek tür ayraç varsa ve ardından tam 3 hane geliyorsa
    binlik ayraç sayılır ('12.999 TL' -> 12999); fiyatlarda 3 ondalık hane kullanılmaz.
    """
    if value is None or isinstance(value, (int, float)):
        return _to_float(value)
    s = re.sub(r"[^\d,.\-]", "", str(value)).strip(".,")
    if "," in s and "." in s:
        decimal = max(",", ".", key=s.rfind)
        s = s.replace("." if decimal == "," else ",", "").replace(decimal, ".")
    elif re.fullmatch(r"\d{1,3}(?:([.,])\d{3})(?:\1\d{3})*", s):
        s = s.replace(".", "").replace(",", "")
    else:
        s = s.replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return None


def _to_specs(value: Any) -> dict[str, str]:
    if not value:
        return {}
    if isinstance(value, Mapping):
        return {str(k): str(v) for k, v in value.items()}
    s = str(value).strip()
    if s.startswith("{"):
        return {str(k): str(v) for k, v in json.loads(s).items()}
    pairs = (p.split("=", 1) for p in s.split(";") if "=" in p)
    return {k.strip(): v.strip() for k, v in pairs}


def _to_reviews(value: Any) -> list[str]:
    if not value:
        return []
    if isinstance(value, list):
        return [r["text"] if isinstance(r, Mapping) else str(r) for r in value]
    return [r.strip() for r in str(value).split("|") if r.strip()]


def product_from_record(
    record: Mapping[str, Any], field_map: Mapping[str, str] | None = None
) -> Product:
    fm = {f: f for f in CANONICAL_FIELDS} | dict(field_map or {})

    def get(name: str) -> Any:
        return record.get(fm[name])

    known = {fm[f] for f in CANONICAL_FIELDS}
    rating_count = _to_price(get("rating_count"))  # "1,299" gibi binlik ayraçlı gelebilir
    return Product(
        id=str(get("id")),
        title=str(get("title") or ""),
        brand=str(get("brand") or ""),
        category=str(get("category") or ""),
        price=_to_price(get("price")),
        rating=_to_float(get("rating")),
        rating_count=int(rating_count) if rating_count else 0,
        stock=_to_stock(get("stock")),
        description=str(get("description") or ""),
        specs=_to_specs(get("specs")),
        reviews=_to_reviews(get("reviews")),
        extra={k: v for k, v in record.items() if k not in known},
    )


def load_products(
    path: str | Path, field_map: Mapping[str, str] | None = None
) -> list[Product]:
    path = Path(path)
    suffix = path.suffix.lower()
    with path.open(encoding="utf-8-sig", newline="") as f:
        if suffix == ".json":
            data = json.load(f)
            records = data["products"] if isinstance(data, Mapping) else data
        elif suffix == ".jsonl":
            records = [json.loads(line) for line in f if line.strip()]
        elif suffix == ".csv":
            records = list(csv.DictReader(f))
        else:
            raise ValueError(f"Desteklenmeyen dosya türü: {suffix} (json, jsonl, csv)")
    return [product_from_record(r, field_map) for r in records]
