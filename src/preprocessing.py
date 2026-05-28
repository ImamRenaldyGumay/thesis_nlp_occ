import re
from typing import Dict, List


IMPORTANT_TERMS = {
    "down",
    "critical",
    "timeout",
    "fail",
    "failed",
    "error",
    "urgent",
    "production",
    "prod",
    "escalate",
    "inform",
    "notify",
    "outage",
    "unreachable",
}


def case_fold(text: str) -> str:
    return str(text).lower().strip()


def clean_text(text: str) -> str:
    text = case_fold(text)
    text = re.sub(r"[^\w\s:%./-]", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def simple_tokenize(text: str) -> List[str]:
    return clean_text(text).split()


def extract_numeric_patterns(text: str) -> Dict[str, List[str]]:
    cleaned = clean_text(text)
    patterns = {
        "percentages": re.findall(r"\b\d+(?:\.\d+)?\s?%", cleaned),
        "durations": re.findall(r"\b\d+(?:\.\d+)?\s?(?:m|min|mins|minute|minutes|h|hr|hour|hours)\b", cleaned),
        "numbers": re.findall(r"\b\d+(?:\.\d+)?\b", cleaned),
        "timestamps": re.findall(r"\b\d{1,2}:\d{2}(?::\d{2})?\b", cleaned),
    }
    return patterns


def preprocess_alert_text(text: str) -> Dict[str, object]:
    cleaned = clean_text(text)
    tokens = simple_tokenize(cleaned)
    important_terms_found = [tok for tok in tokens if tok in IMPORTANT_TERMS]
    numeric_patterns = extract_numeric_patterns(cleaned)
    return {
        "original": str(text),
        "cleaned": cleaned,
        "tokens": tokens,
        "important_terms_found": important_terms_found,
        "numeric_patterns": numeric_patterns,
    }
