from typing import Dict, Tuple


FEATURE_WEIGHTS = {
    "is_core_service": 0.20,
    "val_down": 0.25,
    "val_critical": 0.15,
    "duration_norm": 0.10,
    "has_instruction": 0.10,
    "keyword_critical": 0.05,
    "error_rate": 0.05,
    "is_production": 0.05,
    "freq_last_hour": 0.03,
    "business_hours": 0.02,
}


def validate_weights() -> None:
    total = round(sum(FEATURE_WEIGHTS.values()), 4)
    if total != 1.0:
        raise ValueError(f"Total bobot harus 1.00, saat ini: {total}")


def compute_urgency_score(features: Dict[str, float]) -> float:
    validate_weights()
    score = 0.0
    for feature_name, weight in FEATURE_WEIGHTS.items():
        score += float(features.get(feature_name, 0.0)) * weight
    return max(0.0, min(1.0, score))


def map_priority_level(score: float) -> str:
    if score < 0.25:
        return "Rendah"
    if score < 0.50:
        return "Sedang"
    if score < 0.75:
        return "Tinggi"
    return "Kritis"


def score_and_label(features: Dict[str, float]) -> Tuple[float, str]:
    score = compute_urgency_score(features)
    return score, map_priority_level(score)
