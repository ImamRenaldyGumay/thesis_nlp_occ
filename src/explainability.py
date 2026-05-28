from typing import Dict, List


def build_explanation(features: Dict[str, float], priority_level: str) -> str:
    reasons: List[str] = []
    if features.get("is_core_service", 0) >= 1:
        reasons.append("service termasuk core service")
    if features.get("val_down", 0) >= 1:
        reasons.append("terdapat indikasi service down")
    if features.get("val_critical", 0) >= 1:
        reasons.append("indikator critical terdeteksi")
    if features.get("is_production", 0) >= 1:
        reasons.append("alert terjadi pada environment production")
    if features.get("has_instruction", 0) >= 1:
        reasons.append("pesan memuat instruksi eskalasi")
    if features.get("keyword_critical", 0) >= 1:
        reasons.append("mengandung keyword urgensi eksplisit")
    if features.get("error_rate", 0) >= 0.7:
        reasons.append("error rate relatif tinggi")
    if features.get("freq_last_hour", 0) >= 0.7:
        reasons.append("frekuensi alert 1 jam terakhir tinggi")

    if not reasons:
        reasons.append("tidak ditemukan indikator urgensi yang kuat")

    joined = ", ".join(reasons[:4])
    return f"Alert ini mendapat level {priority_level} karena {joined}."
