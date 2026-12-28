"""Çok Alanlı (Zone / Parametric) E-Ticaret Ürün Arama Motoru — Streamlit Web Demo.

Çalıştırma:
    streamlit run app/streamlit_app.py
"""

from __future__ import annotations

import html
import os
import re
import time
from pathlib import Path

import pandas as pd
import streamlit as st

from zonesearch import Analyzer, Filters, SearchEngine, ZoneWeights
from zonesearch.evaluation.experiment import evaluate, load_weight_sets
from zonesearch.evaluation.qrels import load_qrels
from zonesearch.models import Product, SearchResult, Zone

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DATA = os.environ.get("ZONESEARCH_DATA", "data/sample/products.json")
WEIGHTS_CONFIG = ROOT / "experiments" / "configs" / "weight_sets.json"

EXAMPLE_QUERIES = [
    "sony kulaklık",
    "kablosuz kulaklık fiyat:<5000 stok:var",
    "sessiz süpürge",
    "oyun bilgisayarı -marka:lenovo",
    "fiyat:1000-10000 puan:>=4.5",
]

DEFAULT_PRESETS: dict[str, ZoneWeights] = {
    "default (0.4/0.3/0.2/0.1)": ZoneWeights(0.4, 0.3, 0.2, 0.1),
    "uniform (0.25×4)": ZoneWeights(0.25, 0.25, 0.25, 0.25),
    "title_heavy (0.7/0.1/0.1/0.1)": ZoneWeights(0.7, 0.1, 0.1, 0.1),
    "brand_heavy (0.2/0.5/0.2/0.1)": ZoneWeights(0.2, 0.5, 0.2, 0.1),
    "review_heavy (0.2/0.1/0.2/0.5)": ZoneWeights(0.2, 0.1, 0.2, 0.5),
}

SCORER_OPTIONS = ["bm25f", "bm25", "tfidf", "boolean", "boolean-all"]
_WORD_RE = re.compile(r"([^\W_]+|[\W_]+)")

st.set_page_config(
    page_title="ZoneSearch · Çok Alanlı Ürün Arama Motoru",
    page_icon="🔎",
    layout="wide",
)


def _discover_files(dirs: list[Path], suffixes: set[str], exclude_names: set[str]) -> list[str]:
    found: list[str] = []
    for d in dirs:
        if not d.exists():
            continue
        for p in sorted(d.iterdir()):
            if p.is_file() and p.suffix.lower() in suffixes and p.name not in exclude_names:
                found.append(str(p.relative_to(ROOT)).replace("\\", "/"))
    return found


def _load_presets() -> dict[str, ZoneWeights]:
    if WEIGHTS_CONFIG.exists():
        try:
            return load_weight_sets(WEIGHTS_CONFIG)
        except (ValueError, OSError):
            pass
    return dict(DEFAULT_PRESETS)


@st.cache_resource
def get_engine(rel_path: str, prefix_len: int | None) -> SearchEngine:
    full_path = ROOT / rel_path
    analyzer = Analyzer(fold_ascii=True, prefix_len=prefix_len)
    return SearchEngine.from_file(full_path, analyzer=analyzer)


def _highlight_text(text: str, query_terms: set[str], analyzer: Analyzer) -> str:
    if not text or not query_terms:
        return html.escape(text)
    parts: list[str] = []
    for chunk in _WORD_RE.findall(text):
        escaped = html.escape(chunk)
        analyzed = analyzer(chunk)
        if analyzed and any(t in query_terms for t in analyzed):
            parts.append(
                f'<mark style="background-color:#ffe58f;color:#111;padding:0 3px;'
                f'border-radius:3px;">{escaped}</mark>'
            )
        else:
            parts.append(escaped)
    return "".join(parts)


def _stock_badge(product: Product) -> str:
    if product.stock is None:
        return "📦 Stok bilgisi yok"
    if product.stock > 0:
        return f"✅ Stokta ({product.stock} adet)"
    return "❌ Stokta yok"


def _rank_delta(rank: int, other_rank: int | None) -> str:
    if other_rank is None:
        return "🆕"
    diff = other_rank - rank
    if diff > 0:
        return f"▲ +{diff}"
    if diff < 0:
        return f"▼ {diff}"
    return "="


def _render_result_card(
    rank: int,
    result: SearchResult,
    query_terms: set[str],
    analyzer: Analyzer,
    weights: ZoneWeights,
    scorer_name: str,
) -> None:
    p = result.product
    norm_w = weights.normalized()
    title_html = _highlight_text(p.title, query_terms, analyzer)
    price_str = f"{p.price:,.0f} TL" if p.price is not None else "Fiyat yok"
    rating_str = f"⭐ {p.rating:.1f} ({p.rating_count})" if p.rating is not None else "⭐ —"

    with st.container(border=True):
        c1, c2 = st.columns([3, 2])
        with c1:
            st.markdown(
                f"#### {rank}. {title_html}",
                unsafe_allow_html=True,
            )
            st.caption(f"**{p.brand or '—'}** · {p.category or 'Kategorisiz'} · ID: `{p.id}`")
            st.markdown(f"💰 **{price_str}** &nbsp;|&nbsp; {rating_str} &nbsp;|&nbsp; {_stock_badge(p)}")
            if p.description:
                desc_html = _highlight_text(p.description, query_terms, analyzer)
                st.markdown(f"<small>{desc_html}</small>", unsafe_allow_html=True)
        with c2:
            st.metric("Toplam Skor", f"{result.score:.4f}")
            chart_df = pd.DataFrame(
                {
                    "Bölge": [z.value for z in Zone],
                    "Skor": [round(result.zone_scores.get(z, 0.0), 4) for z in Zone],
                }
            ).set_index("Bölge")
            st.bar_chart(chart_df, height=130)

        with st.expander("🔍 Neden bu sonuç? (Bölge katkıları ve ürün detayları)"):
            rows = []
            for z in Zone:
                z_val = result.zone_scores.get(z, 0.0)
                w_val = norm_w.get(z)
                contrib = z_val if scorer_name == "bm25f" else w_val * z_val
                rows.append(
                    {
                        "Bölge": z.value,
                        "Normalize Ağırlık (g_i)": round(w_val, 3),
                        "Bölge Skoru / Katkı": round(z_val, 4),
                        "Toplama Katkı": round(contrib, 4),
                    }
                )
            st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")

            if p.specs:
                spec_line = " · ".join(f"**{k}:** {v}" for k, v in p.specs.items())
                st.markdown(f"**Teknik Özellikler:** {spec_line}")
            if p.reviews:
                st.markdown("**Müşteri Yorumları:**")
                for rev in p.reviews[:5]:
                    st.markdown(
                        f"- {_highlight_text(rev, query_terms, analyzer)}",
                        unsafe_allow_html=True,
                    )


# ---------------------------------------------------------------------- Sidebar
datasets = _discover_files(
    [ROOT / "data" / "sample", ROOT / "data" / "processed"],
    suffixes={".json", ".jsonl", ".csv"},
    exclude_names={"qrels.json"},
)
if DEFAULT_DATA not in datasets and (ROOT / DEFAULT_DATA).exists():
    datasets.insert(0, DEFAULT_DATA)
if not datasets:
    st.error("Veri seti bulunamadı. `data/sample/products.json` dosyasını kontrol edin.")
    st.stop()

presets = _load_presets()

with st.sidebar:
    st.header("⚙️ Veri ve Model")
    selected_data = st.selectbox("Ürün Kataloğu", datasets, index=0)
    use_stem = st.checkbox("Türkçe F5 Stemming (ilk 5 karakter)", value=False)
    prefix_len = 5 if use_stem else None
    scorer = st.selectbox("Skorlayıcı", SCORER_OPTIONS, index=0)

    st.divider()
    st.header("⚖️ Bölge Ağırlıkları")
    preset_choice = st.selectbox("Hazır Ağırlık Profili", ["Özel", *presets.keys()], index=1)
    base_w = presets[preset_choice] if preset_choice != "Özel" else ZoneWeights()
    w_title = st.slider("Title (Başlık)", 0.0, 1.0, float(base_w.title), 0.05)
    w_brand = st.slider("Brand (Marka)", 0.0, 1.0, float(base_w.brand), 0.05)
    w_desc = st.slider("Description (Açıklama & Specs)", 0.0, 1.0, float(base_w.description), 0.05)
    w_review = st.slider("Review (Yorumlar)", 0.0, 1.0, float(base_w.review), 0.05)

engine = get_engine(selected_data, prefix_len)
products = engine.index.products
prices = [p.price for p in products if p.price is not None]
max_price_val = float(max(prices)) if prices else 100000.0
all_categories = sorted({p.category for p in products if p.category})
all_brands = sorted({p.brand for p in products if p.brand})

with st.sidebar:
    st.divider()
    st.header("🎛️ Parametrik Filtreler")
    lo, hi = st.slider(
        "Fiyat Aralığı (TL)", 0.0, max_price_val, (0.0, max_price_val), step=100.0
    )
    sel_cat = st.multiselect("Kategori", all_categories)
    sel_brand = st.multiselect("Marka (Dahil)", all_brands)
    exc_brand = st.multiselect("Marka (Hariç Tut)", all_brands)
    min_rating = st.slider("Minimum Puan", 0.0, 5.0, 0.0, 0.1)
    stock_choice = st.radio(
        "Stok Durumu", ["Tümü", "Yalnızca Stokta", "Stokta Yok"], horizontal=True
    )
    top_k = int(st.number_input("Maksimum Sonuç (top-k)", 1, 100, 10))

# ---------------------------------------------------------------------- Header
st.title("🔎 Çok Alanlı (Zone / Parametric) E-Ticaret Arama Motoru")
st.caption(
    "Bölgesel Ters Dizin (`title · brand · description · review`) + Parametrik Dizin "
    "(`price · rating · category · brand · stock`) · Boolean, TF-IDF, BM25 ve BM25F"
)

tab_search, tab_ab, tab_lab = st.tabs(
    ["🔎 Ürün Arama & Açıklama", "⚖️ A/B Ağırlık & Skorlayıcı Karşılaştırma", "📊 İndeks & Deney Laboratuvarı"]
)

# ====================================================================== TAB 1
with tab_search:
    if "search_query" not in st.session_state:
        st.session_state.search_query = "sony kulaklık"

    ex_cols = st.columns(len(EXAMPLE_QUERIES))
    for col, eq in zip(ex_cols, EXAMPLE_QUERIES, strict=True):
        if col.button(eq, width="stretch", key=f"ex_{eq}"):
            st.session_state.search_query = eq

    query = st.text_input(
        "Sorgu (serbest metin + `fiyat:`, `puan:`, `marka:`, `-marka:`, `kategori:`, `stok:`)",
        key="search_query",
        placeholder='ör. kablosuz kulaklık fiyat:1000-5000 stok:var -marka:jbl',
    )

    if w_title + w_brand + w_desc + w_review <= 0:
        st.warning("En az bir bölge ağırlığı 0'dan büyük olmalıdır.")
    else:
        weights = ZoneWeights(w_title, w_brand, w_desc, w_review)
        in_stock_val = (
            True if stock_choice == "Yalnızca Stokta"
            else False if stock_choice == "Stokta Yok"
            else None
        )
        filters = Filters.create(
            min_price=lo if lo > 0 else None,
            max_price=hi if hi < max_price_val else None,
            min_rating=min_rating if min_rating > 0 else None,
            categories=sel_cat,
            brands=sel_brand,
            in_stock=in_stock_val,
            exclude_brands=exc_brand,
        )

        try:
            response = engine.search_with_stats(
                query, filters=filters, weights=weights, scorer=scorer, top_k=top_k
            )
        except ValueError as e:
            st.error(f"Sorgu hatası: {e}")
        else:
            m1, m2, m3, m4 = st.columns(4)
            m1.metric("Gösterilen Sonuç", len(response.results))
            m2.metric("Aday → Filtre Sonrası", f"{response.total_candidates} → {response.filtered_count}")
            m3.metric("Sorgu Gecikmesi", f"{response.latency_ms:.3f} ms")
            m4.metric("Skorlayıcı", response.scorer_name)

            norm_str = " · ".join(
                f"{z.value}={response.normalized_weights[z]:.2f}" for z in Zone
            )
            st.caption(
                f"Normalize ağırlıklar: `{norm_str}` | Analiz edilen terimler: "
                f"`{list(response.query_terms)}`"
            )

            if not response.results:
                st.info("Bu sorgu ve parametrik filtrelerle eşleşen ürün bulunamadı.")
            else:
                q_term_set = set(response.query_terms)
                for idx, res in enumerate(response.results, start=1):
                    _render_result_card(
                        idx, res, q_term_set, engine.index.analyzer, weights, response.scorer_name
                    )

# ====================================================================== TAB 2
with tab_ab:
    st.subheader("Aynı Sorguyu İki Farklı Konfigürasyonla Yan Yana Karşılaştır")
    ab_query = st.text_input(
        "Karşılaştırma Sorgusu", value="sony kulaklık", key="ab_query"
    )
    preset_names = list(presets.keys())

    col_a, col_b = st.columns(2)
    with col_a:
        st.markdown("### 🅰️ Sistem A")
        scorer_a = st.selectbox("Skorlayıcı A", SCORER_OPTIONS, index=0, key="ab_sc_a")
        preset_a = st.selectbox("Ağırlık Profili A", preset_names, index=0, key="ab_pr_a")
    with col_b:
        st.markdown("### 🅱️ Sistem B")
        scorer_b = st.selectbox("Skorlayıcı B", SCORER_OPTIONS, index=2, key="ab_sc_b")
        default_b_idx = min(5, len(preset_names) - 1)
        preset_b = st.selectbox("Ağırlık Profili B", preset_names, index=default_b_idx, key="ab_pr_b")

    try:
        resp_a = engine.search_with_stats(
            ab_query, weights=presets[preset_a], scorer=scorer_a, top_k=10
        )
        resp_b = engine.search_with_stats(
            ab_query, weights=presets[preset_b], scorer=scorer_b, top_k=10
        )
    except ValueError as e:
        st.error(str(e))
    else:
        ranks_a = {r.product.id: i for i, r in enumerate(resp_a.results, start=1)}
        ranks_b = {r.product.id: i for i, r in enumerate(resp_b.results, start=1)}

        c_left, c_right = st.columns(2)
        with c_left:
            st.caption(f"⏱ {resp_a.latency_ms:.3f} ms · Ağırlık: `{presets[preset_a]}`")
            for i, r in enumerate(resp_a.results, start=1):
                delta = _rank_delta(i, ranks_b.get(r.product.id))
                st.markdown(
                    f"**{i}. {r.product.title}** (`{r.product.brand}`)  \n"
                    f"Skor: `{r.score:.4f}` · B'ye göre: `{delta}`"
                )
        with c_right:
            st.caption(f"⏱ {resp_b.latency_ms:.3f} ms · Ağırlık: `{presets[preset_b]}`")
            for i, r in enumerate(resp_b.results, start=1):
                delta = _rank_delta(i, ranks_a.get(r.product.id))
                st.markdown(
                    f"**{i}. {r.product.title}** (`{r.product.brand}`)  \n"
                    f"Skor: `{r.score:.4f}` · A'ya göre: `{delta}`"
                )

# ====================================================================== TAB 3
with tab_lab:
    st.subheader("İndeks ve Parametrik Dizin İstatistikleri")
    stats = engine.index.stats()
    z_rows = [
        {
            "Bölge": z_name,
            "Sözlük Boyutu (Benzersiz Terim)": info["vocabulary_size"],
            "Ortalama Doküman Uzunluğu (Terim)": info["avg_doc_length"],
        }
        for z_name, info in stats["zones"].items()
    ]
    st.dataframe(pd.DataFrame(z_rows), hide_index=True, width="stretch")

    p_stats = stats["parametric"]
    p1, p2, p3, p4 = st.columns(4)
    p1.metric("Toplam Ürün", stats["num_docs"])
    p2.metric("Benzersiz Marka", p_stats["unique_brands"])
    p3.metric("Stokta Olan", p_stats["in_stock_count"])
    p4.metric("Stokta Olmayan", p_stats["out_of_stock_count"])

    st.divider()
    st.subheader("Canlı Deney Koşucusu (Ağırlık × Skorlayıcı Değerlendirmesi)")
    qrels_files = [
        rel
        for rel in _discover_files(
            [ROOT / "data" / "sample", ROOT / "data" / "qrels"],
            suffixes={".json"},
            exclude_names={"products.json", "pool.json"},
        )
        if not Path(rel).name.startswith("queries_")
    ]
    if not qrels_files:
        st.info("Değerlendirme için `data/sample/qrels.json` veya `data/qrels/*.json` ekleyin.")
    else:
        sel_qrels = st.selectbox("Qrels Dosyası", qrels_files)
        sel_scorers = st.multiselect(
            "Karşılaştırılacak Skorlayıcılar",
            SCORER_OPTIONS,
            default=["boolean", "tfidf", "bm25", "bm25f"],
        )
        if st.button("🚀 Deneyi Çalıştır", type="primary") and sel_scorers:
            queries = load_qrels(ROOT / sel_qrels)
            eval_rows = []
            for sc in sel_scorers:
                for name, w in presets.items():
                    t0 = time.perf_counter()
                    run = evaluate(engine, queries, w, sc, name=name)
                    avg_ms = (time.perf_counter() - t0) * 1000.0 / max(1, len(queries))
                    eval_rows.append(
                        {
                            "Ağırlık Seti": name,
                            "Skorlayıcı": sc,
                            "P@5": round(run.metrics["P@5"], 4),
                            "nDCG@10": round(run.metrics["nDCG@10"], 4),
                            "MRR": round(run.metrics["MRR"], 4),
                            "MAP": round(run.metrics["MAP"], 4),
                            "ExpCTR@10": round(run.metrics["ExpCTR@10"], 4),
                            "Ort. Gecikme (ms)": round(avg_ms, 3),
                        }
                    )
            df_eval = pd.DataFrame(eval_rows).sort_values("nDCG@10", ascending=False)
            st.dataframe(df_eval, hide_index=True, width="stretch")

            pivot_ndcg = df_eval.pivot(
                index="Ağırlık Seti", columns="Skorlayıcı", values="nDCG@10"
            )
            st.markdown("**nDCG@10 Karşılaştırması (Ağırlık Seti × Skorlayıcı)**")
            st.bar_chart(pivot_ndcg)

    fig_dir = ROOT / "docs" / "report" / "figures"
    saved_figs = sorted(fig_dir.glob("*.png")) if fig_dir.exists() else []
    if saved_figs:
        st.divider()
        st.subheader("Rapor Grafikleri (`docs/report/figures/`)")
        for fig_path in saved_figs:
            st.image(str(fig_path), caption=fig_path.name)
