"""İndeksi diske yazma ve geri yükleme (gzip'li JSON).

Neden pickle değil: pickle dosyası açılırken içindeki kod çalıştırılabilir; ekip içinde paylaşılan bir dosya
için güvenli değildir ve Python sürümüne bağlıdır.

Posting listeleri fark (gap) kodlamasıyla saklanır (Manning et al., Bölüm 5.3):
    {3: 2, 7: 1, 12: 4}  ->  [3, 2, 4, 1, 5, 4]      # doc_id farkı, tf, doc_id farkı, tf, ...
Küçük sayılar çok tekrar ettiği için gzip daha iyi sıkıştırır.

Parametrik dizin ve global df dosyaya yazılmaz; yüklerken ürünlerden ve posting listelerinden kurulur.
"""

from __future__ import annotations

import gzip
import json
import os
from collections import defaultdict
from collections.abc import Mapping
from itertools import accumulate
from pathlib import Path
from typing import TYPE_CHECKING, Any

from zonesearch.models import Product, Zone
from zonesearch.text import Analyzer

if TYPE_CHECKING:
    from zonesearch.index import ZoneIndex

FORMAT = "zonesearch-index"
VERSION = 1


def encode_postings(postings: Mapping[int, int]) -> list[int]:
    out: list[int] = []
    previous = 0
    for doc_id, tf in sorted(postings.items()):
        out += (doc_id - previous, tf)
        previous = doc_id
    return out


def decode_postings(encoded: list[int]) -> dict[int, int]:
    return dict(zip(accumulate(encoded[::2]), encoded[1::2], strict=True))


def save_index(index: ZoneIndex, path: str | Path) -> None:
    path = Path(path)
    a = index.analyzer
    payload = {
        "format": FORMAT,
        "version": VERSION,
        "analyzer": {
            "fold_ascii": a.fold_ascii,
            "stopwords": sorted(a.stopwords),
            "prefix_len": a.prefix_len,
            "min_token_len": a.min_token_len,
            "stemmer": a.stemmer,
        },
        "products": [vars(p) for p in index.products],
        "zones": {
            z.value: {
                "postings": {t: encode_postings(p) for t, p in index._postings[z].items()},
                "doc_len": index._doc_len[z],
                "doc_norm": index._doc_norm[z],
            }
            for z in index.zones
        },
    }
    data = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    path.parent.mkdir(parents=True, exist_ok=True)
    # Önce geçici dosyaya yazılır; işlem yarıda kesilirse eski indeks bozulmaz.
    tmp = path.with_name(path.name + ".tmp")
    try:
        tmp.write_bytes(gzip.compress(data, compresslevel=6, mtime=0))
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def load_index(path: str | Path) -> ZoneIndex:
    from zonesearch.index import ZoneIndex

    data = _read_payload(Path(path))
    options = data["analyzer"]
    analyzer = Analyzer(**{**options, "stopwords": frozenset(options["stopwords"])})
    index = ZoneIndex(analyzer, zones=[Zone(name) for name in data["zones"]])
    index.products = [Product(**p) for p in data["products"]]
    index._id_to_doc = {p.id: i for i, p in enumerate(index.products)}
    for zone in index.zones:
        stored = data["zones"][zone.value]
        index._postings[zone] = defaultdict(
            dict, {t: decode_postings(p) for t, p in stored["postings"].items()}
        )
        index._doc_len[zone] = stored["doc_len"]
        index._doc_norm[zone] = stored["doc_norm"]
    _rebuild_derived(index)
    return index


def _rebuild_derived(index: ZoneIndex) -> None:
    """Dosyada tutulmayan, kayıtlı veriden türetilebilen yapıları kurar.

    `ZoneIndex.add` içinde doldurulan yeni bir yapı eklenirse burada da kurulmalıdır.
    """
    for doc_id, product in enumerate(index.products):
        index.parametric.add(doc_id, product)
    for term in set().union(*(index._postings[z] for z in index.zones)):
        docs: set[int] = set()
        for zone in index.zones:
            docs.update(index.postings(zone, term))
        index._global_df[term] = len(docs)


def _read_payload(path: Path) -> dict[str, Any]:
    try:
        data = json.loads(gzip.decompress(path.read_bytes()))
    except (gzip.BadGzipFile, EOFError, ValueError) as e:
        raise ValueError(f"Geçerli bir indeks dosyası değil: {path}") from e
    if not isinstance(data, dict) or data.get("format") != FORMAT:
        raise ValueError(f"Geçerli bir indeks dosyası değil: {path}")
    if data["version"] != VERSION:
        raise ValueError(
            f"İndeks sürümü uyumsuz ({data['version']}, beklenen {VERSION}). "
            "'zonesearch index' ile yeniden oluşturun."
        )
    return data
