import json
from pathlib import Path
from typing import Dict, List

import pandas as pd
import plotly.express as px
import streamlit as st

from src.explainability import build_explanation
from src.feature_extraction import extract_features_dataframe
from src.scoring import FEATURE_WEIGHTS, score_and_label
from src.utils import ensure_required_columns, load_uploaded_file, to_excel_bytes


st.set_page_config(page_title="OCC Alert Urgency Re-Scoring", layout="wide")

APP_TITLE = "Rule-Based NLP untuk Urgency Re-Scoring Alert OCC"
CORE_SERVICES_DEFAULT = [
    "payment-gateway",
    "core-banking-api",
    "auth-service",
    "transaction-engine",
    "mobile-banking-api",
]


def load_sample_data() -> pd.DataFrame:
    sample_path = Path(__file__).parent / "data" / "sample_alerts.csv"
    return pd.read_csv(sample_path)


def run_scoring_pipeline(df_input: pd.DataFrame, core_services: List[str]) -> pd.DataFrame:
    # Normalisasi skema kolom input agar konsisten untuk seluruh pipeline.
    df = ensure_required_columns(df_input)
    # Ekstraksi fitur rule-based (scanner -> parser -> translator).
    df_features = extract_features_dataframe(df, core_services=core_services)

    urgency_scores = []
    priority_levels = []
    explanations = []
    extracted_features_list = []

    def _safe_float(value: object, default: float = 0.0) -> float:
        # Jika terjadi duplikasi kolom, pandas dapat mengembalikan Series.
        if isinstance(value, pd.Series):
            if value.empty:
                return default
            value = value.iloc[0]
        try:
            converted = pd.to_numeric(value, errors="coerce")
            if pd.isna(converted):
                return default
            return float(converted)
        except Exception:
            return default

    scoring_features = list(FEATURE_WEIGHTS.keys())
    # Evaluator: hitung skor berbobot dan label prioritas untuk setiap alert.
    for _, row in df_features.iterrows():
        feature_dict: Dict[str, float] = {f: _safe_float(row.get(f, 0.0)) for f in scoring_features}
        score, level = score_and_label(feature_dict)
        explanation = build_explanation(feature_dict, level)

        urgency_scores.append(score)
        priority_levels.append(level)
        explanations.append(explanation)
        extracted_features_list.append(json.dumps(feature_dict, ensure_ascii=False))

    df_features["urgency_score"] = urgency_scores
    df_features["priority_level"] = priority_levels
    df_features["extracted_features"] = extracted_features_list
    df_features["explanation"] = explanations
    return df_features


def main() -> None:
    st.title(APP_TITLE)
    st.write(
        "Prototype akademik untuk mengekstraksi fitur teks alert OCC, menghitung urgency re-scoring "
        "berbasis rule, lalu memetakan prioritas menjadi Rendah/Sedang/Tinggi/Kritis."
    )

    with st.expander("Konfigurasi Core Service & Bobot", expanded=False):
        st.markdown("**Core service default** dapat disesuaikan (pisahkan dengan koma).")
        core_services_raw = st.text_input(
            "Daftar core service",
            value=", ".join(CORE_SERVICES_DEFAULT),
        )
        core_services = [x.strip() for x in core_services_raw.split(",") if x.strip()]
        st.markdown("**Bobot fitur (fixed untuk prototype):**")
        st.json(FEATURE_WEIGHTS)

    st.subheader("Input Alert")
    tab_manual, tab_upload = st.tabs(["Input Manual", "Upload CSV/Excel"])

    df_manual = pd.DataFrame()
    with tab_manual:
        manual_text = st.text_area(
            "Masukkan teks alert",
            value="Payment gateway down in production, error rate 92%, please escalate to on-call.",
            height=120,
        )
        c1, c2, c3, c4 = st.columns(4)
        alert_id = c1.text_input("alert_id", "MAN-001")
        severity_system = c2.selectbox("severity_system", ["low", "medium", "high", "critical"], index=2)
        service_name = c3.text_input("service_name", "payment-gateway")
        environment = c4.selectbox("environment", ["production", "prod", "staging", "test", "dev"], index=0)
        c5, c6, c7 = st.columns(3)
        timestamp = c5.text_input("timestamp", "2026-05-27 09:15:00")
        freq_last_hour = c6.number_input("freq_last_hour", min_value=0, max_value=1000, value=8, step=1)
        error_rate = c7.number_input("error_rate", min_value=0.0, max_value=100.0, value=92.0, step=0.1)

        if st.button("Tambahkan Alert Manual"):
            df_manual = pd.DataFrame(
                [
                    {
                        "alert_id": alert_id,
                        "message": manual_text,
                        "severity_system": severity_system,
                        "service_name": service_name,
                        "environment": environment,
                        "timestamp": timestamp,
                        "freq_last_hour": freq_last_hour,
                        "error_rate": error_rate,
                    }
                ]
            )
            st.session_state["manual_df"] = df_manual
            st.success("Alert manual berhasil ditambahkan.")

    df_uploaded = pd.DataFrame()
    with tab_upload:
        uploaded_file = st.file_uploader("Upload file CSV/Excel", type=["csv", "xlsx", "xls"])
        if uploaded_file is not None:
            try:
                df_uploaded = load_uploaded_file(uploaded_file)
                st.success(f"File berhasil dimuat: {uploaded_file.name}")
                st.dataframe(df_uploaded.head(10), use_container_width=True)
            except Exception as e:
                st.error(f"Gagal membaca file: {e}")

    st.markdown("---")
    st.subheader("Atau gunakan sample data")
    use_sample = st.checkbox("Gunakan sample data jika belum ada input/upload", value=True)

    df_source = pd.DataFrame()
    # Prioritas sumber data: input manual > upload file > sample data.
    if "manual_df" in st.session_state and not st.session_state["manual_df"].empty:
        df_source = st.session_state["manual_df"]
    elif not df_uploaded.empty:
        df_source = df_uploaded
    elif use_sample:
        df_source = load_sample_data()

    if df_source.empty:
        st.info("Belum ada data untuk diproses.")
        return

    df_result = run_scoring_pipeline(df_source, core_services=core_services)

    st.subheader("Filter Hasil")
    f1, f2, f3 = st.columns(3)
    priority_options = sorted(df_result["priority_level"].dropna().unique().tolist())
    selected_priority = f1.multiselect(
        "Filter priority_level",
        options=priority_options,
        default=priority_options,
    )
    service_options = sorted(df_result["service_name"].dropna().astype(str).unique().tolist())
    selected_service = f2.multiselect(
        "Filter service_name",
        options=service_options,
        default=service_options,
    )
    env_options = sorted(df_result["environment"].dropna().astype(str).unique().tolist())
    selected_env = f3.multiselect(
        "Filter environment",
        options=env_options,
        default=env_options,
    )

    # Jika user mengosongkan filter, fallback ke semua opsi agar tabel tidak terlihat "hilang".
    filters_reset = False
    if not selected_priority:
        selected_priority = priority_options
        filters_reset = True
    if not selected_service:
        selected_service = service_options
        filters_reset = True
    if not selected_env:
        selected_env = env_options
        filters_reset = True
    if filters_reset:
        st.info("Ada filter yang kosong, sehingga otomatis direset ke semua opsi.")

    # Dataset hasil yang dipakai oleh semua komponen tampilan di bawah.
    filtered = df_result[
        df_result["priority_level"].isin(selected_priority)
        & df_result["service_name"].astype(str).isin(selected_service)
        & df_result["environment"].astype(str).isin(selected_env)
    ].copy()

    st.subheader("Ringkasan NLP Rule-Based")
    st.caption("Menampilkan alur Scanner, Parser, Translator, dan Evaluator untuk alert terpilih.")
    if filtered.empty:
        st.info("Tidak ada data setelah filter, ringkasan NLP rule-based tidak dapat ditampilkan.")
    else:
        # Pilih satu alert untuk menampilkan jejak NLP yang lebih detail.
        alert_options = filtered["alert_id"].astype(str).tolist()
        selected_alert_id = st.selectbox(
            "Pilih alert untuk melihat detail NLP",
            options=alert_options,
            index=0,
            key="nlp_alert_selector",
        )
        selected_row = filtered[filtered["alert_id"].astype(str) == selected_alert_id].iloc[0]
        token_stream = selected_row.get("_token_stream", [])
        parsed_output = selected_row.get("_parsed", {})

        translator_keys = list(FEATURE_WEIGHTS.keys())
        translator_output = {k: float(pd.to_numeric(selected_row.get(k, 0.0), errors="coerce") or 0.0) for k in translator_keys}

        score_value = float(pd.to_numeric(selected_row.get("urgency_score", 0.0), errors="coerce") or 0.0)
        level_value = str(selected_row.get("priority_level", "N/A"))

        c_scanner, c_parser = st.columns(2)
        with c_scanner:
            st.markdown("**Scanner (token berlabel)**")
            st.json(token_stream)
        with c_parser:
            st.markdown("**Parser (hasil ekstraksi pola)**")
            st.json(parsed_output)

        c_translator, c_evaluator = st.columns(2)
        with c_translator:
            st.markdown("**Translator (fitur terstruktur)**")
            st.json(translator_output)
        with c_evaluator:
            st.markdown("**Evaluator (skor & level prioritas)**")
            st.metric("Urgency Score", f"{score_value:.4f}")
            st.write(f"Priority Level: **{level_value}**")

        st.markdown("**Penjelasan Per Langkah (1 alert)**")
        # Breakdown kontribusi tiap fitur terhadap skor akhir.
        contributions = []
        for feature_name, weight in FEATURE_WEIGHTS.items():
            feature_value = float(pd.to_numeric(selected_row.get(feature_name, 0.0), errors="coerce") or 0.0)
            contribution = feature_value * float(weight)
            contributions.append(
                {
                    "feature": feature_name,
                    "value": round(feature_value, 4),
                    "weight": round(float(weight), 4),
                    "contribution": round(contribution, 4),
                }
            )

        contrib_df = pd.DataFrame(contributions).sort_values("contribution", ascending=False)
        st.dataframe(contrib_df, use_container_width=True)

        active_rules = []
        parsed_metric_values = parsed_output.get("metric_values", []) if isinstance(parsed_output, dict) else []
        issue_start_value = parsed_output.get("issue_start_time") if isinstance(parsed_output, dict) else None
        duration_raw = float(pd.to_numeric(selected_row.get("_duration_minutes_raw", 0.0), errors="coerce") or 0.0)

        if translator_output.get("val_down", 0.0) >= 1.0:
            active_rules.append("- `val_down=1`: terdeteksi indikasi down (kata seperti `down/outage` atau pola `val: 0`).")
        if translator_output.get("val_critical", 0.0) >= 1.0:
            active_rules.append("- `val_critical=1`: terdeteksi kata critical/high/severe/major atau nilai metrik melewati threshold.")
        if translator_output.get("has_instruction", 0.0) >= 1.0:
            active_rules.append("- `has_instruction=1`: terdeteksi instruksi tindakan seperti `inform/notify/escalate/check`.")
        if translator_output.get("keyword_critical", 0.0) >= 1.0:
            active_rules.append("- `keyword_critical=1`: mengandung kata urgensi seperti `critical/urgent/down/timeout`.")
        if translator_output.get("is_production", 0.0) >= 1.0:
            active_rules.append("- `is_production=1`: environment terdeteksi production/prod.")
        if issue_start_value:
            active_rules.append(
                f"- Durasi insiden dihitung dari pola `Issue start at {issue_start_value}` ke waktu event (`timestamp/TIME`)."
            )
        elif duration_raw > 0:
            active_rules.append("- Durasi insiden diambil dari pola teks seperti `30m` atau `1h`.")
        if parsed_metric_values:
            active_rules.append(f"- Nilai metrik yang terdeteksi parser: `{parsed_metric_values}`.")

        if not active_rules:
            active_rules.append("- Tidak ada rule kuat yang aktif; skor lebih banyak dipengaruhi fitur numerik/kontekstual.")

        st.markdown("\n".join(active_rules))
        st.caption("Skor akhir = jumlah semua kontribusi (`feature_value x weight`) pada tabel di atas.")

        st.markdown("---")
    st.subheader("Tabel Hasil Ekstraksi Fitur")
    feature_cols = [
        "alert_id",
        "message",
        "is_core_service",
        "val_down",
        "val_critical",
        "duration_norm",
        "has_instruction",
        "keyword_critical",
        "error_rate",
        "is_production",
        "freq_last_hour",
        "business_hours",
    ]
    st.dataframe(filtered[feature_cols], use_container_width=True)

    st.subheader("Tabel Hasil Scoring")
    score_cols = [
        "alert_id",
        "message",
        "severity_system",
        "urgency_score",
        "priority_level",
        "extracted_features",
        "explanation",
    ]
    st.dataframe(filtered[score_cols], use_container_width=True)

    c1, c2 = st.columns(2)
    with c1:
        fig_dist = px.histogram(
            filtered,
            x="priority_level",
            color="priority_level",
            category_orders={"priority_level": ["Rendah", "Sedang", "Tinggi", "Kritis"]},
            title="Distribusi Priority Level",
        )
        st.plotly_chart(fig_dist, use_container_width=True)
    with c2:
        fig_comp = px.scatter(
            filtered,
            x="severity_system",
            y="urgency_score",
            color="priority_level",
            hover_data=["alert_id", "service_name", "environment"],
            title="Perbandingan Severity System vs Urgency Score",
        )
        st.plotly_chart(fig_comp, use_container_width=True)

    st.subheader("Download Hasil")
    # Export hasil akhir agar dapat dipakai untuk analisis lanjutan / lampiran penelitian.
    csv_data = filtered.to_csv(index=False).encode("utf-8")
    excel_data = to_excel_bytes(filtered, sheet_name="urgency_results")
    d1, d2 = st.columns(2)
    d1.download_button("Download CSV", data=csv_data, file_name="occ_urgency_results.csv", mime="text/csv")
    d2.download_button(
        "Download Excel",
        data=excel_data,
        file_name="occ_urgency_results.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )


# Entry point aplikasi Streamlit:
# Menjalankan seluruh alur dashboard (input -> ekstraksi fitur -> scoring -> visualisasi -> export).
if __name__ == "__main__":
    main()
