"""Web demo (Streamlit).

Çalıştırma:  streamlit run app/streamlit_app.py
"""

from __future__ import annotations

import os

import streamlit as st

from zonesearch import Filters, SearchEngine, ZoneWeights
from zonesearch.models import Zone

DATA = os.environ.get("ZONESEARCH_DATA", "data/sample/products.json")

st.set_page_config(page_title="Zone Search", page_icon="🔎", layout="wide")


@st.cache_resource
def get_engine(path: str) -> SearchEngine:
    return SearchEngine.from_file(path)


engine = get_engine(DATA)
products = engine.index.products
prices = [p.price for p in products if p.price is not None]

with st.sidebar:
    st.header("Bölge ağırlıkları")
    w_title = st.slider("Title", 0.0, 1.0, 0.4, 0.05)
    w_brand = st.slider("Brand", 0.0, 1.0, 0.3, 0.05)
    w_desc = st.slider("Description", 0.0, 1.0, 0.2, 0.05)
    w_review = st.slider("Review", 0.0, 1.0, 0.1, 0.05)
    scorer = st.radio("Skorlayıcı", ["tfidf", "boolean", "boolean-all"], horizontal=True)

    st.header("Filtreler")
    lo, hi = st.slider(
        "Fiyat (TL)", 0.0, float(max(prices)), (0.0, float(max(prices))), step=100.0
    )
    categories = sorted({p.category for p in products})
    sel_cat = st.multiselect("Kategori", categories)
    sel_brand = st.multiselect("Marka", sorted({p.brand for p in products}))
    min_rating = st.slider("Minimum puan", 0.0, 5.0, 0.0, 0.1)
    top_k = st.number_input("Sonuç sayısı", 1, 100, 10)

st.title("🔎 Çok Alanlı Ürün Arama")
query = st.text_input(
    "Sorgu", placeholder='ör. kablosuz kulaklık   |   laptop marka:asus fiyat:<60000'
)

total = w_title + w_brand + w_desc + w_review
if total == 0:
    st.warning("En az bir bölge ağırlığı > 0 olmalı.")
    st.stop()

weights = ZoneWeights(w_title, w_brand, w_desc, w_review)
filters = Filters.create(
    min_price=lo or None,
    max_price=hi if hi < max(prices) else None,
    min_rating=min_rating or None,
    categories=sel_cat,
    brands=sel_brand,
)
st.caption(f"Normalize ağırlıklar: {weights.normalized()}")

try:
    results = engine.search(query, filters=filters, weights=weights, scorer=scorer, top_k=top_k)
except ValueError as e:
    st.error(str(e))
    st.stop()

st.write(f"**{len(results)}** sonuç")
for i, r in enumerate(results, start=1):
    p = r.product
    with st.container(border=True):
        c1, c2 = st.columns([3, 2])
        with c1:
            st.markdown(f"**{i}. {p.title}**  \n{p.brand} · {p.category}")
            st.markdown(f"💰 {p.price:,.0f} TL · ⭐ {p.rating} ({p.rating_count})")
        with c2:
            st.markdown(f"Skor: **{r.score:.3f}**")
            st.bar_chart({z.value: [r.zone_scores.get(z, 0.0)] for z in Zone}, height=120)
