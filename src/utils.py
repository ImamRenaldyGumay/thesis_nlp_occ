from io import BytesIO
from typing import Dict, Optional

import pandas as pd


REQUIRED_COLUMNS_DEFAULTS: Dict[str, object] = {
    "alert_id": "",
    "message": "",
    "severity_system": "medium",
    "service_name": "unknown_service",
    "environment": "unknown",
    "timestamp": pd.Timestamp.now().strftime("%Y-%m-%d %H:%M:%S"),
    "freq_last_hour": 0,
    "error_rate": 0.0,
}

THESIS_COLUMN_ALIASES = {
    "time": "timestamp",
    "stream": "environment",
    "application": "service_name",
    "message": "message",
    "severity": "severity_system",
}


def ensure_required_columns(df: pd.DataFrame) -> pd.DataFrame:
    output = df.copy()
    normalized_columns = {str(col).strip().lower(): col for col in output.columns}

    # Samakan format kolom dataset tesis (TIME/STREAM/APPLICATION/MESSAGE/SEVERITY)
    # ke skema internal aplikasi.
    rename_map: Dict[str, str] = {}
    for raw_col, target_col in THESIS_COLUMN_ALIASES.items():
        source_col = normalized_columns.get(raw_col)
        if source_col and source_col != target_col and target_col not in output.columns:
            rename_map[source_col] = target_col
    if rename_map:
        output = output.rename(columns=rename_map)

    for col, default in REQUIRED_COLUMNS_DEFAULTS.items():
        if col not in output.columns:
            output[col] = default
    for col in REQUIRED_COLUMNS_DEFAULTS:
        output[col] = output[col].fillna(REQUIRED_COLUMNS_DEFAULTS[col])

    # Jika alert_id kosong (umum pada dataset OCC mentah), buat ID berurutan
    # agar UI filter/selectbox tetap bisa dipakai.
    alert_id_series = output["alert_id"].astype(str).str.strip()
    missing_mask = alert_id_series.eq("") | alert_id_series.str.lower().eq("nan")
    if missing_mask.any():
        output = output.reset_index(drop=True)
        alert_id_series = output["alert_id"].astype(str).str.strip()
        missing_mask = alert_id_series.eq("") | alert_id_series.str.lower().eq("nan")
        generated_ids = [f"AUTO-{i + 1:04d}" for i in range(len(output))]
        output.loc[missing_mask, "alert_id"] = [generated_ids[i] for i in range(len(output)) if missing_mask.iloc[i]]

    return output


def load_uploaded_file(uploaded_file) -> pd.DataFrame:
    if uploaded_file is None:
        return pd.DataFrame()
    filename = uploaded_file.name.lower()
    if filename.endswith(".csv"):
        return pd.read_csv(uploaded_file)
    if filename.endswith(".xlsx") or filename.endswith(".xls"):
        return pd.read_excel(uploaded_file, engine="openpyxl")
    raise ValueError("Format file tidak didukung. Gunakan CSV atau Excel.")


def normalize_value(value: float, min_val: float, max_val: float) -> float:
    if max_val == min_val:
        return 0.0
    val = (float(value) - min_val) / (max_val - min_val)
    return max(0.0, min(1.0, val))


def to_excel_bytes(df: pd.DataFrame, sheet_name: str = "results") -> bytes:
    buffer = BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name=sheet_name)
    return buffer.getvalue()


def parse_timestamp(value: object) -> Optional[pd.Timestamp]:
    try:
        if value is None:
            return None
        text = str(value).strip()
        if text == "" or text.lower() == "nan":
            return None

        # Coba format eksplisit dulu untuk menghindari warning ambiguous day/month.
        explicit_formats = [
            "%Y-%m-%d %H:%M:%S",
            "%Y-%m-%d %H:%M",
            "%d/%m/%Y %H:%M:%S",
            "%d/%m/%Y %H:%M",
            "%Y/%m/%d %H:%M:%S",
            "%Y/%m/%d %H:%M",
        ]
        for fmt in explicit_formats:
            ts = pd.to_datetime(text, format=fmt, errors="coerce")
            if not pd.isna(ts):
                return ts

        # Fallback parser dengan dayfirst=True untuk format seperti 27/05/2026.
        ts = pd.to_datetime(text, errors="coerce", dayfirst=True)
        if pd.isna(ts):
            return None
        return ts
    except Exception:
        return None
