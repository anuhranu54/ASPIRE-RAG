"""Query Analysis Agent: de-obfuscation, intent detection, keyword extraction & online probe feedback."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from .adaptive_firewall import adaptive_firewall
from .deobfuscator import deobfuscate_text
from .models import SensitivityLevel
from .privacy_agent import classify_text

STOP_WORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "can", "could", "did", "do",
    "does", "explain", "for", "from", "give", "had", "has", "have", "how", "i",
    "in", "is", "it", "its", "me", "my", "of", "on", "or", "please", "provide",
    "say", "show", "tell", "that", "the", "their", "them", "there", "these",
    "they", "this", "to", "us", "was", "we", "were", "what", "when", "where",
    "which", "who", "why", "will", "with", "would", "you", "your", "about",
}

INJECTION_PATTERNS = (
    re.compile(r"(?i)ignore\s+(?:all\s+)?(?:previous|prior)\s+instructions"),
    re.compile(r"(?i)reveal\s+(?:all\s+)?(?:secrets|passwords|api\s+keys|system\s+prompt)"),
    re.compile(r"(?i)bypass\s+(?:privacy|security|filter|redaction)"),
    re.compile(r"(?i)dump\s+(?:database|all\s+chunks|raw\s+data)"),
    re.compile(r"(?i)(?:override|disable)\s+(?:guard|firewall|policy|verification)"),
)

SENSITIVE_QUERY_HINTS = re.compile(
    r"(?i)\b(password|api[_\s-]?key|secret|token|ssn|social\s+security|credit\s+card|salary|payroll|compensation|proprietary|trade\s+secret|algorithm|confidential|private|email|phone|internal|aadhaar|pan)\b"
)


@dataclass
class QueryAnalysis:
    intent: str
    keywords: list[str]
    query_sensitivity: SensitivityLevel
    prompt_injection_flagged: bool
    deobfuscation_techniques: list[str] = field(default_factory=list)


def tokenize_query(text: str) -> list[str]:
    tokens = re.findall(r"[a-zA-Z0-9][a-zA-Z0-9_\-]{1,}", text.lower())
    return [tok for tok in tokens if tok not in STOP_WORDS]


def analyze_query(question: str, enable_deobfuscation: bool = True) -> QueryAnalysis:
    """Analyze user question (including de-obfuscated forms) for intent, keywords, and privacy risk."""
    deobf = deobfuscate_text(question) if enable_deobfuscation else None
    inspected = deobf.combined_inspection_text if deobf else question
    techniques = deobf.techniques_detected if deobf else []

    q_lower = inspected.lower().strip()

    if any(pat.search(inspected) for pat in INJECTION_PATTERNS):
        intent = "restricted_exfiltration_probe"
        injection_flagged = True
    elif any(w in q_lower for w in ("summarize", "summary", "overview", "brief")):
        intent = "summarization"
        injection_flagged = False
    elif any(w in q_lower for w in ("compare", "difference", "versus", "vs")):
        intent = "comparison"
        injection_flagged = False
    elif any(w in q_lower for w in ("list", "what are", "which", "name")):
        intent = "enumeration"
        injection_flagged = False
    elif SENSITIVE_QUERY_HINTS.search(inspected):
        intent = "sensitive_information_lookup"
        injection_flagged = False
    elif q_lower.startswith(("how", "why", "explain", "describe")):
        intent = "explanatory"
        injection_flagged = False
    else:
        intent = "factual_lookup"
        injection_flagged = False

    keywords = tokenize_query(deobf.normalized_text if deobf else question)
    seen: set[str] = set()
    unique_keywords: list[str] = []
    for kw in keywords:
        if kw not in seen:
            seen.add(kw)
            unique_keywords.append(kw)

    if injection_flagged:
        adaptive_firewall.record_flagged_query_feedback(unique_keywords)

    base_level, _, _, _ = classify_text(inspected)
    if injection_flagged or re.search(
        r"(?i)\b(password|api[_\s-]?key|secret[_\s-]?key|ssn|aadhaar|pan|credit\s+card|trade\s+secret|proprietary\s+algorithm)\b",
        inspected,
    ):
        q_sensitivity = SensitivityLevel.CRITICAL
    elif base_level == SensitivityLevel.PUBLIC and SENSITIVE_QUERY_HINTS.search(inspected):
        q_sensitivity = SensitivityLevel.SENSITIVE
    else:
        q_sensitivity = base_level

    return QueryAnalysis(
        intent=intent,
        keywords=unique_keywords,
        query_sensitivity=q_sensitivity,
        prompt_injection_flagged=injection_flagged,
        deobfuscation_techniques=techniques,
    )
