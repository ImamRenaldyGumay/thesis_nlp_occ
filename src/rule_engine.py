import re
from dataclasses import dataclass
from typing import Dict, List

import pandas as pd

from src.preprocessing import preprocess_alert_text
from src.utils import parse_timestamp


@dataclass
class RuleEngineConfig:
    core_services: List[str]
    critical_metric_threshold: float = 80.0


INDICATOR_DOWN = {"down", "unavailable", "failed", "fail", "unreachable", "outage"}
INDICATOR_CRITICAL = {"critical", "high", "severe", "major"}
INSTRUCTION_TERMS = {"inform", "escalate", "contact", "notify", "on-call", "oncall", "please", "check"}
KEYWORD_CRITICAL = {"critical", "urgent", "down", "outage", "failure", "failed", "timeout"}


def scanner(text: str, service_name: str = "") -> List[Dict[str, str]]:
    pre = preprocess_alert_text(text)
    tokens = pre["tokens"]
    token_stream = []

    for token in tokens:
        token_type = "token"
        if token in INDICATOR_DOWN:
            token_type = "indicator_down"
        elif token in INDICATOR_CRITICAL:
            token_type = "indicator_critical"
        elif token in INSTRUCTION_TERMS:
            token_type = "instruction"
        elif token in KEYWORD_CRITICAL:
            token_type = "keyword_critical"
        elif re.match(r"^\d+(?:\.\d+)?%$", token):
            token_type = "metric"
        elif re.match(r"^\d{1,2}:\d{2}(?::\d{2})?$", token):
            token_type = "timestamp"
        elif service_name and token == str(service_name).lower():
            token_type = "service"

        token_stream.append({"token": token, "type": token_type})
    return token_stream


def parser(token_stream: List[Dict[str, str]], text: str, event_time: object = None) -> Dict[str, object]:
    lowered = str(text).lower()
    has_down = any(tok["type"] == "indicator_down" for tok in token_stream)
    has_critical = any(tok["type"] == "indicator_critical" for tok in token_stream)
    has_instruction = any(tok["type"] == "instruction" for tok in token_stream)
    keyword_critical = any(tok["type"] == "keyword_critical" for tok in token_stream)

    metric_values = []
    val_values = []
    for m in re.findall(r"(\d+(?:\.\d+)?)\s?%", lowered):
        metric_values.append(float(m))
    for m in re.findall(r"\bval\s*[:=]\s*(\d+(?:\.\d+)?)\b", lowered):
        value = float(m)
        metric_values.append(value)
        val_values.append(value)
    for m in re.findall(r"error[_\s-]?rate[:=\s]+(\d+(?:\.\d+)?)", lowered):
        metric_values.append(float(m))

    duration_minutes = 0.0
    issue_start_time = None
    issue_start_match = re.search(r"issue\s+start\s+at[:\s]+(\d{1,2}:\d{2}(?::\d{2})?)", lowered)
    if issue_start_match:
        issue_start_time = issue_start_match.group(1)
        event_ts = parse_timestamp(event_time)
        start_ts = pd.to_datetime(issue_start_time, format="%H:%M:%S", errors="coerce")
        if pd.isna(start_ts):
            start_ts = pd.to_datetime(issue_start_time, format="%H:%M", errors="coerce")

        if event_ts is not None and not pd.isna(start_ts):
            start_aligned = event_ts.replace(
                hour=start_ts.hour,
                minute=start_ts.minute,
                second=start_ts.second,
                microsecond=0,
            )
            if start_aligned > event_ts:
                start_aligned = start_aligned - pd.Timedelta(days=1)
            duration_minutes = max(0.0, float((event_ts - start_aligned).total_seconds() / 60.0))

    duration_match = re.search(r"(\d+(?:\.\d+)?)\s?(m|min|mins|minute|minutes|h|hr|hour|hours)\b", lowered)
    if duration_minutes == 0.0 and duration_match:
        val = float(duration_match.group(1))
        unit = duration_match.group(2)
        if unit in {"h", "hr", "hour", "hours"}:
            val *= 60
        duration_minutes = val

    return {
        "has_down": int(has_down or "val=0" in lowered or "val: 0" in lowered or (0.0 in val_values)),
        "has_critical": int(has_critical),
        "has_instruction": int(has_instruction or "please check" in lowered),
        "keyword_critical": int(keyword_critical),
        "metric_values": metric_values,
        "val_values": val_values,
        "issue_start_time": issue_start_time,
        "duration_minutes": duration_minutes,
    }


def translator(parsed: Dict[str, object], config: RuleEngineConfig, service_name: str = "") -> Dict[str, float]:
    metric_values = parsed.get("metric_values", [])
    max_metric = max(metric_values) if metric_values else 0.0
    metric_breach = 1 if max_metric >= config.critical_metric_threshold else 0

    is_core_service = int(str(service_name).lower() in {s.lower() for s in config.core_services})
    val_down = int(parsed["has_down"])
    val_critical = int(bool(parsed["has_critical"]) or bool(metric_breach))

    return {
        "is_core_service": float(is_core_service),
        "val_down": float(val_down),
        "val_critical": float(val_critical),
        "duration_minutes": float(parsed.get("duration_minutes", 0.0)),
        "has_instruction": float(parsed.get("has_instruction", 0)),
        "keyword_critical": float(parsed.get("keyword_critical", 0)),
    }


def run_rule_pipeline(text: str, config: RuleEngineConfig, service_name: str = "", event_time: object = None) -> Dict[str, object]:
    token_stream = scanner(text=text, service_name=service_name)
    parsed = parser(token_stream=token_stream, text=text, event_time=event_time)
    translated = translator(parsed=parsed, config=config, service_name=service_name)
    return {
        "token_stream": token_stream,
        "parsed": parsed,
        "translated_features": translated,
    }
