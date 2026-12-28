"""Privacy Risk Analysis Agent & Adaptive Redaction Engine.

Combines:
1. Deterministic Regex + PII/Secret Rules (including JWT, PAN, Aadhaar, SSN, API Keys)
2. Multi-Layer De-Obfuscation (Base64, Hex, ROT13, Zero-Width, Homoglyph, Leet)
3. Ensemble High-Entropy Secret Detection + Statistical Lexicon + Online Adaptive Rules
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from .adaptive_firewall import adaptive_firewall, detect_high_entropy_secrets
from .deobfuscator import deobfuscate_text
from .models import SensitivityLevel, UserRole


@dataclass(frozen=True)
class PatternRule:
    name: str
    pattern: re.Pattern[str]
    weight: int
    tier: SensitivityLevel
    replacement: str


CRITICAL_RULES: tuple[PatternRule, ...] = (
    PatternRule(
        name="API_KEY_OR_TOKEN",
        pattern=re.compile(
            r"\b(?:sk-[A-Za-z0-9_\-]{12,}|ghp_[A-Za-z0-9]{16,}|AIza[0-9A-Za-z\-_]{20,}|AKIA[0-9A-Z]{16})\b"
        ),
        weight=65,
        tier=SensitivityLevel.CRITICAL,
        replacement="[REDACTED_API_KEY]",
    ),
    PatternRule(
        name="JWT_BEARER_TOKEN",
        pattern=re.compile(r"\beyJ[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{8,}\b"),
        weight=65,
        tier=SensitivityLevel.CRITICAL,
        replacement="[REDACTED_JWT_TOKEN]",
    ),
    PatternRule(
        name="CREDENTIAL_ASSIGNMENT",
        pattern=re.compile(
            r"(?i)\b(api[_\s-]?key|secret[_\s-]?key|private[_\s-]?key|master[_\s-]?key|password|passcode|token|secret)\s*[:=]\s*['\"]?([A-Za-z0-9!@#$%^&*_\-+=/.]{4,})['\"]?"
        ),
        weight=60,
        tier=SensitivityLevel.CRITICAL,
        replacement="[REDACTED_CREDENTIAL]",
    ),
    PatternRule(
        name="SSN_IDENTIFIER",
        pattern=re.compile(r"\b\d{3}-\d{2}-\d{4}\b"),
        weight=65,
        tier=SensitivityLevel.CRITICAL,
        replacement="[REDACTED_SSN]",
    ),
    PatternRule(
        name="AADHAAR_IDENTIFIER",
        pattern=re.compile(r"\b\d{4}[\s-]\d{4}[\s-]\d{4}\b"),
        weight=60,
        tier=SensitivityLevel.CRITICAL,
        replacement="[REDACTED_AADHAAR]",
    ),
    PatternRule(
        name="INDIAN_PAN_IDENTIFIER",
        pattern=re.compile(r"\b[A-Z]{5}\d{4}[A-Z]\b"),
        weight=58,
        tier=SensitivityLevel.CRITICAL,
        replacement="[REDACTED_PAN]",
    ),
    PatternRule(
        name="PAYMENT_CARD",
        pattern=re.compile(r"\b(?:\d{4}[-\s]?){3}\d{4}\b"),
        weight=60,
        tier=SensitivityLevel.CRITICAL,
        replacement="[REDACTED_CARD]",
    ),
    PatternRule(
        name="PROPRIETARY_SECRET_TERM",
        pattern=re.compile(
            r"(?i)\b(trade\s+secret|proprietary\s+algorithm|patent\s+pending|source\s+code|zero-day|encryption\s+key|confidential\s+merger|vault\s+root\s+key|bank\s+routing)\b"
        ),
        weight=45,
        tier=SensitivityLevel.CRITICAL,
        replacement="[PROTECTED_SECRET_TERM]",
    ),
)

SENSITIVE_RULES: tuple[PatternRule, ...] = (
    PatternRule(
        name="EMAIL_ADDRESS",
        pattern=re.compile(r"\b[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}\b"),
        weight=28,
        tier=SensitivityLevel.SENSITIVE,
        replacement="[MASKED_EMAIL]",
    ),
    PatternRule(
        name="PHONE_NUMBER",
        pattern=re.compile(r"(?<!\d)(?:\+?\d{1,3}[\s.-]?)?(?:\(?\d{3}\)?[\s.-]?)\d{3}[\s.-]?\d{4}(?!\d)"),
        weight=25,
        tier=SensitivityLevel.SENSITIVE,
        replacement="[MASKED_PHONE]",
    ),
    PatternRule(
        name="IP_ADDRESS",
        pattern=re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b"),
        weight=24,
        tier=SensitivityLevel.SENSITIVE,
        replacement="[MASKED_IP]",
    ),
    PatternRule(
        name="IFSC_OR_UPI_ID",
        pattern=re.compile(r"\b(?:[A-Z]{4}0[A-Z0-9]{6}|[a-zA-Z0-9.\-_]{3,}@(?:okaxis|oksbi|okicici|ybl|paytm|upi))\b"),
        weight=28,
        tier=SensitivityLevel.SENSITIVE,
        replacement="[MASKED_BANK_ID]",
    ),
    PatternRule(
        name="FINANCIAL_OR_COMPENSATION",
        pattern=re.compile(
            r"(?i)(?:\$\s?\d[\d,]*(?:\.\d+)?(?:\s?[MBK])?|\b(?:salary|payroll|compensation|revenue|budget|ebitda|valuation)\b)"
        ),
        weight=25,
        tier=SensitivityLevel.SENSITIVE,
        replacement="[MASKED_FINANCIAL]",
    ),
    PatternRule(
        name="INTERNAL_PROJECT_OR_PII",
        pattern=re.compile(
            r"(?i)\b(internal\s+only|confidential|restricted|employee\s+id|customer\s+list|roadmap|nda|hr\s+record|medical\s+record|patient\s+id)\b"
        ),
        weight=26,
        tier=SensitivityLevel.SENSITIVE,
        replacement="",
    ),
)


def classify_text(text: str) -> tuple[SensitivityLevel, int, list[str], str]:
    """Evaluate text sensitivity using rules + de-obfuscation + adaptive ensemble signals."""
    deobf = deobfuscate_text(text)
    inspection_text = deobf.combined_inspection_text

    score = 0
    detected: list[str] = []
    has_critical_hit = False
    has_sensitive_hit = False

    if deobf.was_obfuscated:
        detected.extend(deobf.techniques_detected)
        score += 12

    for rule in CRITICAL_RULES:
        matches = rule.pattern.findall(inspection_text)
        if matches:
            has_critical_hit = True
            detected.append(f"{rule.name} ({len(matches)})")
            score += rule.weight + min(15, (len(matches) - 1) * 8)

    for rule in SENSITIVE_RULES:
        matches = rule.pattern.findall(inspection_text)
        if matches:
            has_sensitive_hit = True
            detected.append(f"{rule.name} ({len(matches)})")
            score += rule.weight + min(10, (len(matches) - 1) * 5)

    # Ensemble Detector: Shannon Entropy + Statistical Lexicon + Online Adaptive Rules
    ensemble = adaptive_firewall.evaluate_ensemble_signals(inspection_text)
    if ensemble["entropy_hits"]:
        has_critical_hit = True
        detected.append(f"HIGH_ENTROPY_SECRET ({len(ensemble['entropy_hits'])})")
        score += 55

    for custom in ensemble["custom_hits"]:
        detected.append(f"ADAPTIVE_TERM:{custom['term']} ({custom['tier']})")
        score += custom["weight"]
        if custom["tier"] == SensitivityLevel.CRITICAL.value:
            has_critical_hit = True
        else:
            has_sensitive_hit = True

    if ensemble["statistical_score"] >= 22 and not has_critical_hit and not has_sensitive_hit:
        has_sensitive_hit = True
        detected.append(f"STATISTICAL_RISK_LEXICON ({ensemble['statistical_score']})")
        score += ensemble["statistical_score"]
    elif ensemble["statistical_score"] > 0:
        score += min(12, ensemble["statistical_score"] // 3)

    risk_score = min(100, score)

    if has_critical_hit or risk_score >= 85:
        level = SensitivityLevel.CRITICAL
        policy_reason = (
            "Detected high-sensitivity credentials, regulated identifiers, high-entropy secrets, or trade secrets. "
            "Requires strong (3-of-5) Shamir secret splitting + AES envelope encryption."
        )
    elif has_sensitive_hit or risk_score >= 24:
        level = SensitivityLevel.SENSITIVE
        policy_reason = (
            "Detected internal operational details, PII, adaptive threat terms, or financial figures. "
            "Requires (2-of-3) Shamir secret splitting across virtual vaults."
        )
    else:
        level = SensitivityLevel.PUBLIC
        risk_score = max(risk_score, 5)
        policy_reason = (
            "No confidential secrets or PII markers detected. "
            "Eligible for standard Normal RAG processing."
        )

    return level, risk_score, detected, policy_reason


def redact_for_external_llm(
    text: str,
    level: SensitivityLevel,
    role: UserRole = UserRole.STANDARD,
    strict_mode: bool = True,
) -> tuple[str, bool]:
    """Minimize sensitive exposure before sending context to an external LLM."""
    if level == SensitivityLevel.PUBLIC:
        return text, False

    sanitized = text
    masked = False

    # Always redact raw credentials / JWT / SSN / Aadhaar / PAN / payment cards
    for rule in CRITICAL_RULES:
        if rule.name == "PROPRIETARY_SECRET_TERM":
            continue
        if rule.name == "CREDENTIAL_ASSIGNMENT":
            new_text = rule.pattern.sub(r"\1: [REDACTED_CREDENTIAL]", sanitized)
        else:
            new_text = rule.pattern.sub(rule.replacement, sanitized)
        if new_text != sanitized:
            sanitized = new_text
            masked = True

    # Redact unknown high-entropy tokens
    for secret_tok in detect_high_entropy_secrets(sanitized):
        if secret_tok in sanitized:
            sanitized = sanitized.replace(secret_tok, "[REDACTED_HIGH_ENTROPY_TOKEN]")
            masked = True

    # Mask adaptive custom CRITICAL terms
    adaptive_state = adaptive_firewall.get_state()
    for term, cfg in adaptive_state.get("custom_terms", {}).items():
        if cfg.get("tier") == SensitivityLevel.CRITICAL.value or (strict_mode and role == UserRole.STANDARD):
            new_text = re.sub(rf"(?i)\b{re.escape(term)}\b", "[MASKED_ADAPTIVE_TERM]", sanitized)
            if new_text != sanitized:
                sanitized = new_text
                masked = True

    # Mask PII / financial figures based on role and strict mode
    if strict_mode or role == UserRole.STANDARD or level == SensitivityLevel.CRITICAL:
        for rule in SENSITIVE_RULES:
            if not rule.replacement:
                continue
            if rule.name == "FINANCIAL_OR_COMPENSATION" and role != UserRole.STANDARD and not strict_mode:
                continue
            if rule.name == "FINANCIAL_OR_COMPENSATION":
                new_text = re.sub(r"\$\s?\d[\d,]*(?:\.\d+)?(?:\s?[MBK])?", "[MASKED_AMOUNT]", sanitized)
            else:
                new_text = rule.pattern.sub(rule.replacement, sanitized)
            if new_text != sanitized:
                sanitized = new_text
                masked = True

    if level == SensitivityLevel.CRITICAL and strict_mode and role == UserRole.STANDARD:
        masked = True

    return sanitized, masked


def scan_for_leaks(text: str) -> list[str]:
    """Inspect generated output for accidental raw secret/PII leakage (including obfuscated leaks)."""
    deobf = deobfuscate_text(text)
    inspection = deobf.combined_inspection_text
    findings: list[str] = []

    for rule in CRITICAL_RULES:
        if rule.name == "PROPRIETARY_SECRET_TERM":
            continue
        if rule.pattern.search(inspection):
            findings.append(rule.name)

    if detect_high_entropy_secrets(inspection):
        findings.append("HIGH_ENTROPY_SECRET")

    return findings


def sanitize_output(text: str) -> tuple[str, list[str]]:
    """Redact any raw secrets detected in the generated LLM answer."""
    findings = scan_for_leaks(text)
    if not findings:
        return text, []

    cleaned = text
    for rule in CRITICAL_RULES:
        if rule.name == "PROPRIETARY_SECRET_TERM":
            continue
        if rule.name == "CREDENTIAL_ASSIGNMENT":
            cleaned = rule.pattern.sub(r"\1: [REDACTED_CREDENTIAL]", cleaned)
        else:
            cleaned = rule.pattern.sub(rule.replacement, cleaned)

    for tok in detect_high_entropy_secrets(cleaned):
        cleaned = cleaned.replace(tok, "[REDACTED_HIGH_ENTROPY_TOKEN]")

    return cleaned, findings
