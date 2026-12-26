"""Opsiyonel gövdeleyiciler (Snowball).

Çekirdek kütüphane bağımlılıksız kalsın diye `snowballstemmer` yalnızca kullanıldığında yüklenir::

    pip install -e ".[stem]"
"""

from __future__ import annotations

from functools import cache, lru_cache

_SNOWBALL_LANGUAGES = {"snowball-tr": "turkish", "snowball-en": "english"}
STEMMERS = tuple(_SNOWBALL_LANGUAGES)


@cache
def _load(name: str):
    if name not in _SNOWBALL_LANGUAGES:
        raise ValueError(f"Bilinmeyen gövdeleyici '{name}'. Seçenekler: {list(STEMMERS)}")
    try:
        import snowballstemmer
    except ImportError as e:
        raise ValueError(f"'{name}' için ek paket gerekli: pip install snowballstemmer") from e
    return snowballstemmer.stemmer(_SNOWBALL_LANGUAGES[name])


def check_available(name: str) -> None:
    """Ad geçersizse ya da paket kurulu değilse ValueError fırlatır."""
    _load(name)


@lru_cache(maxsize=500_000)
def stem(name: str, token: str) -> str:
    # Saf Python Snowball yavaştır; kelimeler çok tekrar ettiğinden önbellek indekslemeyi hızlandırır.
    return _load(name).stemWord(token)
