"""Alaka Yargılama (qrels) ve Yargıcılar Arası Uyum (κ) Streamlit Uygulaması.

Çalıştırma:
    streamlit run app/judge_app.py
"""

from __future__ import annotations

from pathlib import Path

import streamlit as st

from zonesearch import SearchEngine
from zonesearch.evaluation import (
    JudgedQuery,
    build_pool,
    evaluate_agreement,
    load_pool,
    load_qrels,
    merge_qrels,
    save_pool,
    save_qrels,
)
from zonesearch.evaluation.experiment import load_weight_sets
from zonesearch.models import Product

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CATALOG = (
    ROOT / "data" / "processed" / "appliances.jsonl"
    if (ROOT / "data" / "processed" / "appliances.jsonl").exists()
    else ROOT / "data" / "sample" / "products.json"
)
DEFAULT_QUERIES = (
    ROOT / "data" / "qrels" / "queries_appliances.json"
    if (ROOT / "data" / "processed" / "appliances.jsonl").exists()
    else ROOT / "data" / "sample" / "qrels.json"
)
DEFAULT_WEIGHTS = ROOT / "experiments" / "configs" / "weight_sets.json"
DEFAULT_POOL = ROOT / "data" / "qrels" / "pool.json"

GRADE_OPTIONS = [None, 0, 1, 2]
GRADE_LABELS = {
    None: "— Seçilmedi",
    0: "0 — Alakasız",
    1: "1 — Kısmen alakalı",
    2: "2 — Tam alakalı",
}


@st.cache_resource(show_spinner="Katalog indeksleniyor...")
def get_engine(catalog_path: str) -> SearchEngine:
    return SearchEngine.from_file(catalog_path)


def _format_filters(q: JudgedQuery) -> str:
    f = q.filters
    parts: list[str] = []
    if f.min_price is not None:
        parts.append(f"min_price≥{f.min_price}")
    if f.max_price is not None:
        parts.append(f"max_price≤{f.max_price}")
    if f.min_rating is not None:
        parts.append(f"min_rating≥{f.min_rating}")
    if f.brands:
        parts.append(f"brands={sorted(f.brands)}")
    if f.exclude_brands:
        parts.append(f"exclude_brands={sorted(f.exclude_brands)}")
    if f.categories:
        parts.append(f"categories={sorted(f.categories)}")
    if f.in_stock is not None:
        parts.append(f"in_stock={f.in_stock}")
    return ", ".join(parts) if parts else "Yok"


def _render_product_card(product: Product) -> None:
    st.markdown(f"**{product.title}** (`{product.id}`)")
    price_str = f"{product.price:.2f}" if product.price is not None else "—"
    rating_str = f"{product.rating:.1f}" if product.rating is not None else "—"
    meta = (
        f"Marka: **{product.brand or '—'}** · "
        f"Kategori: **{product.category or '—'}** · "
        f"Fiyat: **{price_str}** · "
        f"Puan: **{rating_str}** ({product.rating_count} oy)"
    )
    st.caption(meta)
    if product.description:
        preview = product.description[:280] + ("…" if len(product.description) > 280 else "")
        st.write(preview)
    if product.reviews:
        with st.expander(f"Müşteri yorumları ({len(product.reviews)})"):
            for rev in product.reviews[:5]:
                st.markdown(f"- {rev[:300]}")


def _render_judging_tab() -> None:
    st.sidebar.header("Yargılama Ayarları")
    annotator = st.sidebar.selectbox("Yargıcı", ["alize", "mert", "yusuf", "diger"])
    if annotator == "diger":
        annotator = st.sidebar.text_input("Yargıcı adı", value="misafir").strip() or "misafir"

    catalog_path = st.sidebar.text_input("Katalog dosyası", value=str(DEFAULT_CATALOG))
    queries_path = st.sidebar.text_input("Sorgu dosyası", value=str(DEFAULT_QUERIES))
    pool_path = st.sidebar.text_input("Havuz dosyası (pool.json)", value=str(DEFAULT_POOL))
    out_path = st.sidebar.text_input(
        "Çıktı qrels dosyası",
        value=str(ROOT / "data" / "qrels" / f"qrels_{annotator}.json"),
    )
    pool_depth = st.sidebar.slider("Havuz derinliği (top-k)", min_value=3, max_value=20, value=10)

    if not Path(catalog_path).exists():
        st.error(f"Katalog dosyası bulunamadı: `{catalog_path}`")
        return
    if not Path(queries_path).exists():
        st.error(f"Sorgu dosyası bulunamadı: `{queries_path}`")
        return

    engine = get_engine(catalog_path)
    products_by_id = {p.id: p for p in engine.index.products}

    # Mevcut çıktı dosyası varsa kaldığı yerden yükle, yoksa şablon sorgu dosyasını aç
    source_path = out_path if Path(out_path).exists() else queries_path
    state_key = f"judgments::{source_path}"
    if state_key not in st.session_state:
        loaded = load_qrels(source_path)
        st.session_state[state_key] = {
            "queries": loaded,
            "grades": {q.id: dict(q.judgments) for q in loaded},
        }

    queries: list[JudgedQuery] = st.session_state[state_key]["queries"]
    grades_map: dict[str, dict[str, int]] = st.session_state[state_key]["grades"]

    # Havuz yükle veya oluştur
    pool_key = f"pool::{pool_path}::{catalog_path}"
    if st.sidebar.button("Havuzu oluştur / yenile", use_container_width=True):
        weight_sets = load_weight_sets(DEFAULT_WEIGHTS)
        pool = build_pool(engine, queries, weight_sets, depth=pool_depth, seed=42)
        save_pool(pool, pool_path)
        st.session_state[pool_key] = pool
        st.sidebar.success(f"Havuz kaydedildi ({sum(len(v) for v in pool.values())} çift).")

    if pool_key not in st.session_state:
        if Path(pool_path).exists():
            st.session_state[pool_key] = load_pool(pool_path)
        else:
            weight_sets = load_weight_sets(DEFAULT_WEIGHTS)
            st.session_state[pool_key] = build_pool(engine, queries, weight_sets, depth=pool_depth, seed=42)

    pool: dict[str, list[str]] = st.session_state[pool_key]

    # İlerleme göstergesi
    total_pairs = sum(len(pool.get(q.id, [])) for q in queries)
    judged_pairs = sum(
        1 for q in queries for pid in pool.get(q.id, []) if pid in grades_map.get(q.id, {})
    )
    progress = judged_pairs / total_pairs if total_pairs else 0.0
    st.sidebar.progress(progress, text=f"İlerleme: {judged_pairs} / {total_pairs} ({progress:.0%})")

    if st.sidebar.button("Yargıları kaydet", type="primary", use_container_width=True):
        updated = [
            JudgedQuery(
                id=q.id,
                text=q.text,
                judgments=grades_map.get(q.id, {}),
                filters=q.filters,
                query_type=q.query_type,
            )
            for q in queries
        ]
        save_qrels(updated, out_path, annotator=annotator, note=f"{annotator} alaka yargıları")
        st.sidebar.success(f"Kaydedildi: {out_path}")

    with st.expander("Yargı Ölçeği Özeti (0 / 1 / 2)"):
        st.markdown(
            "- **2 — Tam alakalı:** Doğru ürün tipi + varsa doğru marka ve istenen özellik.\n"
            "- **1 — Kısmen alakalı:** Aynı tip ama farklı marka, özellik belirsiz ya da yedek parça.\n"
            "- **0 — Alakasız:** Farklı kategori, alakasız parça veya filtre koşulunu ihlal eden ürün."
        )

    # Etiketler sabit kalmalı: değişen bir sayaç, Streamlit'in seçimi ilk sorguya döndürmesine yol açar.
    query_labels = [f"{item.id} · {item.text} [{item.query_type or 'genel'}]" for item in queries]
    selected_idx = st.selectbox("Sorgu seçin", range(len(queries)), format_func=lambda i: query_labels[i])
    q = queries[selected_idx]

    st.subheader(f"{q.id}: “{q.text}”")
    st.caption(f"Sorgu tipi: **{q.query_type or 'genel'}** · Parametrik filtreler: **{_format_filters(q)}**")

    candidates = pool.get(q.id, [])
    if not candidates:
        st.info("Bu sorgu için havuzda aday ürün bulunamadı.")
        return

    q_grades = grades_map.setdefault(q.id, {})
    query_progress = st.empty()
    for idx, pid in enumerate(candidates, start=1):
        product = products_by_id.get(pid)
        if product is None:
            continue
        with st.container(border=True):
            col_info, col_grade = st.columns([3, 1])
            with col_info:
                st.markdown(f"##### #{idx}")
                _render_product_card(product)
            with col_grade:
                current = q_grades.get(pid, None)
                choice = st.radio(
                    "Alaka derecesi",
                    options=GRADE_OPTIONS,
                    index=GRADE_OPTIONS.index(current),
                    format_func=lambda v: GRADE_LABELS[v],
                    key=f"grade::{annotator}::{q.id}::{pid}",
                )
                if choice is None:
                    q_grades.pop(pid, None)
                else:
                    q_grades[pid] = int(choice)

    done = sum(1 for pid in candidates if pid in q_grades)
    query_progress.caption(f"Bu sorguda puanlanan: **{done} / {len(candidates)}**")


def _render_agreement_tab() -> None:
    st.subheader("Yargıcılar Arası Uyum (Cohen's κ / Fleiss' κ) ve Birleştirme")
    qrels_dir = ROOT / "data" / "qrels"
    available = sorted(p for p in qrels_dir.glob("qrels_*.json")) if qrels_dir.exists() else []

    if len(available) < 2:
        st.info(
            "Karşılaştırma için `data/qrels/` altında en az 2 yargıcı dosyası "
            "(`qrels_<isim>.json`) gereklidir."
        )
        return

    selected_files = st.multiselect(
        "Karşılaştırılacak qrels dosyalarını seçin",
        options=available,
        default=available,
        format_func=lambda p: p.name,
    )
    if len(selected_files) < 2:
        st.warning("En az 2 dosya seçin.")
        return

    qrels_by_annotator = {p.stem.replace("qrels_", ""): load_qrels(p) for p in selected_files}
    report = evaluate_agreement(qrels_by_annotator)

    c1, c2, c3 = st.columns(3)
    c1.metric("Ortak (sorgu, ürün) çifti", report.num_items)
    c2.metric("Tam uyum oranı", f"{report.exact_agreement:.1%}")
    c3.metric("Fleiss' κ", f"{report.fleiss_kappa:.3f}" if report.fleiss_kappa is not None else "—")

    st.markdown("#### İkili Cohen's κ")
    pair_rows = [
        {
            "Yargıcı Çifti": f"{a} ↔ {b}",
            "Cohen's κ (ağırlıksız)": round(report.pairwise_cohens_kappa[(a, b)], 4),
            "Cohen's κ (kuadratik)": round(report.pairwise_weighted_kappa[(a, b)], 4),
        }
        for a, b in report.pairwise_cohens_kappa
    ]
    st.dataframe(pair_rows, use_container_width=True, hide_index=True)

    st.markdown(f"#### Anlaşmazlıklar ({len(report.disagreements)})")
    if report.disagreements:
        dis_rows = [
            {
                "Sorgu": f"{d.query_id}: {d.query_text}",
                "Ürün": d.product_id,
                "Fark": d.spread,
                **d.grades,
            }
            for d in report.disagreements
        ]
        st.dataframe(dis_rows, use_container_width=True, hide_index=True)
    else:
        st.success("Tüm yargıcılar tüm öğelerde tam uzlaşı içinde!")

    st.divider()
    strategy = st.radio("Birleştirme stratejisi", ["median", "majority"], horizontal=True)
    merged_out = st.text_input("Uzlaşı qrels çıktı yolu", value=str(qrels_dir / "qrels_consensus.json"))
    if st.button("Uzlaşı dosyasını oluştur", type="primary"):
        merged = merge_qrels(qrels_by_annotator, strategy=strategy)
        save_qrels(merged, merged_out, note=f"Uzlaşı qrels ({strategy}, {', '.join(report.annotators)})")
        st.success(f"Uzlaşı qrels kaydedildi: {merged_out}")


def main() -> None:
    st.set_page_config(page_title="ZoneSearch — Alaka Yargılama", layout="wide")
    st.title("ZoneSearch · Alaka Yargılama ve Uyum Aracı")
    tab_judge, tab_agree = st.tabs(["1. Alaka Yargılama", "2. Yargıcılar Arası Uyum (κ)"])
    with tab_judge:
        _render_judging_tab()
    with tab_agree:
        _render_agreement_tab()


if __name__ == "__main__":
    main()
