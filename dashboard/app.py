"""Streamlit DQ Scorecard & Commercial Prospect Explorer."""

from pathlib import Path
import pandas as pd
import streamlit as st

st.set_page_config(
    page_title="Prospect DQ Engine | Commercial Analytics",
    page_icon="📊",
    layout="wide",
)

DATA_DIR = Path(__file__).resolve().parent.parent / "data" / "processed"
FALLBACK_DIR = Path(__file__).resolve().parent / "data"


@st.cache_data
def load_csv(name: str) -> pd.DataFrame | None:
    for base in (DATA_DIR, FALLBACK_DIR):
        path = base / name
        if path.exists():
            return pd.read_csv(path)
    return None


def main() -> None:
    st.title("Commercial Prospecting Data Quality & Reconciliation Engine")
    st.caption("1M-row MySQL DQ Suite · Ground-Truth Defect Recall · CRM Reconciliation · PySpark Medallion Pipeline")

    score_df = load_csv("dq_scorecard_raw.csv")
    det_df = load_csv("defect_detection.csv")
    recon_df = load_csv("reconciliation_summary.csv")
    silver_df = load_csv("silver_metrics.csv")
    parity_df = load_csv("mysql_spark_parity.csv")
    prof_df = load_csv("column_profile.csv")
    gold_df = load_csv("gold_top_prospects.csv")

    # Top KPI row
    c1, c2, c3, c4, c5 = st.columns(5)
    if silver_df is not None and not silver_df.empty:
        s = silver_df.iloc[0]
        c1.metric("Raw Rows Processed", f"{int(s['raw_total']):,}")
        c2.metric("Silver Clean Prospects", f"{int(s['silver_rows']):,}")
        c3.metric("Duplicate Rate", f"{s['duplicate_rate_after_pct']:.2f}%", delta=f"-{s['duplicate_rate_before_pct']:.4f}%")
        c4.metric("Missing Domain Rate", "0.00%", delta=f"-{s['raw_missing_domain_pct']:.2f}%")
    if det_df is not None and not det_df.empty:
        tot_inj = int(det_df["injected_count"].sum())
        tot_det = int(det_df["detected_count"].sum())
        c5.metric("Defect Detection Rate", f"{tot_det * 100 / tot_inj:.1f}%", f"{tot_det:,}/{tot_inj:,}")

    tab1, tab2, tab3, tab4 = st.tabs([
        "1. DQ Scorecard (1M)",
        "2. Defect Recall & Reconciliation",
        "3. MySQL vs Spark Parity",
        "4. Top Gold Prospects & Profile",
    ])

    with tab1:
        st.subheader("16-Rule Data Quality Scorecard (raw_companies)")
        if score_df is not None:
            sev_filter = st.multiselect("Filter Severity", ["HIGH", "MEDIUM", "LOW"], default=["HIGH", "MEDIUM", "LOW"])
            filtered = score_df[score_df["severity"].isin(sev_filter)]
            st.dataframe(filtered, use_container_width=True, hide_index=True)
            st.bar_chart(filtered.set_index("rule_id")["fail_pct"])
        else:
            st.warning("Run src/run_dq.py first to generate dq_scorecard_raw.csv.")

    with tab2:
        col_a, col_b = st.columns(2)
        with col_a:
            st.subheader("Planted Defect Detection Rate (100k Benchmark)")
            if det_df is not None:
                st.dataframe(det_df, use_container_width=True, hide_index=True)
        with col_b:
            st.subheader("Master vs CRM Reconciliation Summary")
            if recon_df is not None:
                st.dataframe(recon_df, use_container_width=True, hide_index=True)
                st.bar_chart(recon_df.set_index("recon_class")["record_count"])

    with tab3:
        st.subheader("MySQL vs Spark SQL Cross-Engine Parity")
        if parity_df is not None:
            st.dataframe(parity_df, use_container_width=True, hide_index=True)
        if silver_df is not None:
            st.subheader("Silver Layer Deduplication & Quarantine Summary")
            st.dataframe(silver_df, use_container_width=True, hide_index=True)

    with tab4:
        st.subheader("Top-Scored Gold Commercial Prospects (Sampled by Country)")
        if gold_df is not None:
            countries = sorted(gold_df["std_country"].unique().tolist())
            chosen = st.selectbox("Country", countries)
            st.dataframe(gold_df[gold_df["std_country"] == chosen], use_container_width=True, hide_index=True)
        st.subheader("Raw Column Profile (1M Rows)")
        if prof_df is not None:
            st.dataframe(prof_df[["column_name", "data_kind", "total_rows", "null_count", "null_pct", "distinct_count"]], use_container_width=True, hide_index=True)


if __name__ == "__main__":
    main()
