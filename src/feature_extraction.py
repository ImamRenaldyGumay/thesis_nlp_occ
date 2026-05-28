from typing import Dict, List

import pandas as pd

from src.rule_engine import RuleEngineConfig, run_rule_pipeline
from src.utils import normalize_value, parse_timestamp


def _business_hours_flag(timestamp_value: object) -> int:
    ts = parse_timestamp(timestamp_value)
    if ts is None:
        return 0
    return int(8 <= ts.hour < 17)


def _is_production_flag(env: object) -> int:
    return int(str(env).strip().lower() in {"production", "prod"})


def _build_rule_config(core_services: List[str]) -> RuleEngineConfig:
    return RuleEngineConfig(core_services=core_services)


def extract_features_dataframe(df: pd.DataFrame, core_services: List[str]) -> pd.DataFrame:
    output = df.copy()
    config = _build_rule_config(core_services)

    freq_series = pd.to_numeric(output.get("freq_last_hour", 0), errors="coerce").fillna(0.0)
    error_rate_series = pd.to_numeric(output.get("error_rate", 0), errors="coerce").fillna(0.0)

    freq_min, freq_max = float(freq_series.min()), float(freq_series.max())
    err_min, err_max = float(error_rate_series.min()), float(error_rate_series.max())

    duration_values = []
    rule_results: List[Dict[str, object]] = []
    for _, row in output.iterrows():
        message = row.get("message", "")
        service = row.get("service_name", "")
        event_time = row.get("timestamp", None)
        result = run_rule_pipeline(text=message, config=config, service_name=service, event_time=event_time)
        rule_results.append(result)
        duration_values.append(result["translated_features"]["duration_minutes"])

    dur_min = float(min(duration_values)) if duration_values else 0.0
    dur_max = float(max(duration_values)) if duration_values else 0.0

    feature_rows = []
    for i, (_, row) in enumerate(output.iterrows()):
        translated = rule_results[i]["translated_features"]
        duration_norm = normalize_value(translated["duration_minutes"], dur_min, dur_max) if duration_values else 0.0
        feature_row = {
            "is_core_service": translated["is_core_service"],
            "val_down": translated["val_down"],
            "val_critical": translated["val_critical"],
            "duration_norm": duration_norm,
            "has_instruction": translated["has_instruction"],
            "keyword_critical": translated["keyword_critical"],
            "error_rate": normalize_value(float(pd.to_numeric(row.get("error_rate", 0), errors="coerce") or 0), err_min, err_max),
            "is_production": float(_is_production_flag(row.get("environment", ""))),
            "freq_last_hour": normalize_value(float(pd.to_numeric(row.get("freq_last_hour", 0), errors="coerce") or 0), freq_min, freq_max),
            "business_hours": float(_business_hours_flag(row.get("timestamp"))),
            "_duration_minutes_raw": translated["duration_minutes"],
            "_token_stream": rule_results[i]["token_stream"],
            "_parsed": rule_results[i]["parsed"],
        }
        feature_rows.append(feature_row)

    feature_df = pd.DataFrame(feature_rows)
    # Hindari kolom duplikat saat concat (contoh: error_rate, freq_last_hour).
    # Nilai final untuk kolom yang overlap harus berasal dari feature_df (hasil normalisasi/ekstraksi).
    overlap_cols = [col for col in feature_df.columns if col in output.columns]
    if overlap_cols:
        output = output.drop(columns=overlap_cols, errors="ignore")

    return pd.concat([output.reset_index(drop=True), feature_df.reset_index(drop=True)], axis=1)
