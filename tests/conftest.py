from pathlib import Path

import pytest

from zonesearch import SearchEngine, ZoneIndex
from zonesearch.models import Product

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "data" / "sample" / "products.json"


@pytest.fixture
def tiny_products() -> list[Product]:
    return [
        Product(id="a", title="Sony Kablosuz Kulaklık", brand="Sony", category="Elektronik > Kulaklık",
                price=3000, rating=4.5, description="Bluetooth kulaklık", reviews=["harika ses"]),
        Product(id="b", title="JBL Kulaklık", brand="JBL", category="Elektronik > Kulaklık",
                price=1500, rating=4.0, description="kablolu", reviews=["Sony'den daha ucuz"]),
        Product(id="c", title="Kahve Makinesi", brand="Philips", category="Ev & Yaşam > Kahve Makinesi",
                price=5000, rating=4.8, description="espresso", reviews=["sessiz"]),
    ]


@pytest.fixture
def tiny_index(tiny_products) -> ZoneIndex:
    return ZoneIndex().add_all(tiny_products)


@pytest.fixture
def tiny_engine(tiny_index) -> SearchEngine:
    return SearchEngine(tiny_index)


@pytest.fixture(scope="session")
def sample_engine() -> SearchEngine:
    return SearchEngine.from_file(SAMPLE)
