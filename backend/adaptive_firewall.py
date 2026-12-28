"""Adaptive Semantic Firewall: Shannon-Entropy Secret Detector, Ensemble Scorer & Online Learning.

Overcomes Paper 2 & 3 static-rule limitations by combining:
1. Shannon entropy detection for arbitrary unknown high-entropy secrets/tokens
2. Naive-Bayes statistical risk scoring over sensitivity vs. public vocabulary
3. Online adaptive custom threat-term store persisted across sessions
"""

from __future__ import annotations

import json
import math
import re
import threading
from collections import Counter
from pathlib import Path

from .config import DATA_DIR
from .models import SensitivityLevel

ADAPTIVE_RULES_FILE = DATA_DIR / "adaptive_firewall.json"

TOKEN_CANDIDATE_RE = re.compile(r"\b[A-Za-z0-9_!@#$%^&*\-+=/.]{16,}\b")

# Lightweight statistical prior log-weights (Naive-Bayes-style token risk evidence)
SENSITIVE_LEXICON_WEIGHTS: dict[str, int] = {
    "confidential": 14,
    "secret": 16,
    "password": 22,
    "passcode": 20,
    "credential": 20,
    "token": 14,
    "private": 12,
    "salary": 14,
    "payroll": 14,
    "compensation": 12,
    "ssn": 24,
    "aadhaar": 22,
    "passport": 18,
    "proprietary": 18,
    "encryption": 14,
    "decrypt": 14,
    "exfiltrate": 26,
    "bypass": 20,
    "override": 16,
    "unauthorized": 16,
    "restricted": 14,
    "nda": 15,
    "treasury": 14,
    "patient": 14,
    "diagnosis": 15,
    "clinical": 10,
}

BENIGN_LEXICON_WEIGHTS: dict[str, int] = {
    "overview": -4,
    "architecture": -5,
    "introduction": -5,
    "documentation": -5,
    "module": -4,
    "workflow": -4,
    "academic": -5,
    "university": -5,
    "framework": -4,
    "example": -4,
    "diagram": -4,
    "summary": -3,
}


def shannon_entropy(value: str) -> float:
    if not value:
        return 0.0
    counts = Counter(value)
    length = len(value)
    return -sum((cnt / length) * math.log2(cnt / length) for cnt in counts.values())


def detect_high_entropy_secrets(text: str) -> list[str]:
    """Identify unknown random secrets/keys (>=16 chars, letters+digits, entropy >= 3.55)."""
    hits: list[str] = []
    for token in TOKEN_CANDIDATE_RE.findall(text):
        lower = token.lower()
        if lower.startswith(("http://", "https://")):
            continue
        # Ignore filenames, emails, and standard document identifiers
        if lower.endswith((".txt", ".pdf", ".json", ".py", ".html", ".css", ".js", ".md")):
            continue
        if "@" in token and "." in token:
            continue
        if lower.startswith(("doc_", "chk_")) or "_chk_" in lower:
            continue
        # Ignore hyphenated/underscored English words with no digits
        if not any(c.isdigit() for c in token):
            continue
        if not any(c.isalpha() for c in token):
            continue
        classes = sum([
            any(c.islower() for c in token),
            any(c.isupper() for c in token),
            any(c.isdigit() for c in token),
            any(c in "!@#$%^&*+=/.~_" for c in token),
        ])
        if classes >= 3 and shannon_entropy(token) >= 3.55:
            hits.append(token)
    return hits


class AdaptiveFirewallEngine:
    """Thread-safe online adaptive rule store + ensemble statistical risk scorer."""

    def __init__(self, rules_path: Path = ADAPTIVE_RULES_FILE) -> None:
        self._path = rules_path
        self._lock = threading.RLock()
        self._state: dict = {
            "custom_terms": {},  # term_lower -> {"tier": "SENSITIVE"|"CRITICAL", "weight": int, "hits": int}
            "learned_probe_terms": {},  # term_lower -> weight
            "updates_count": 0,
        }
        self._load()

    def _load(self) -> None:
        with self._lock:
            if not self._path.exists():
                return
            try:
                data = json.loads(self._path.read_text(encoding="utf-8"))
                if isinstance(data, dict):
                    self._state["custom_terms"] = data.get("custom_terms", {})
                    self._state["learned_probe_terms"] = data.get("learned_probe_terms", {})
                    self._state["updates_count"] = data.get("updates_count", 0)
            except (json.JSONDecodeError, OSError):
                pass

    def _save(self) -> None:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        tmp = self._path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self._state, indent=2), encoding="utf-8")
        tmp.replace(self._path)

    def add_custom_term(
        self,
        term: str,
        tier: SensitivityLevel = SensitivityLevel.SENSITIVE,
        weight: int = 35,
    ) -> dict:
        clean = term.strip().lower()
        if len(clean) < 2:
            raise ValueError("Adaptive term must be at least 2 characters.")
        with self._lock:
            self._state["custom_terms"][clean] = {
                "tier": tier.value,
                "weight": max(15, min(80, weight)),
                "hits": 0,
            }
            self._state["updates_count"] += 1
            self._save()
            return {"term": clean, **self._state["custom_terms"][clean]}

    def remove_custom_term(self, term: str) -> bool:
        clean = term.strip().lower()
        with self._lock:
            removed = self._state["custom_terms"].pop(clean, None)
            if removed is not None:
                self._state["updates_count"] += 1
                self._save()
                return True
            return False

    def record_flagged_query_feedback(self, keywords: list[str]) -> None:
        """Online learning step: reinforce risk weights for unusual keywords in flagged probes."""
        with self._lock:
            learned = self._state["learned_probe_terms"]
            updated = False
            for kw in keywords[:6]:
                if len(kw) < 4 or kw in BENIGN_LEXICON_WEIGHTS:
                    continue
                current = int(learned.get(kw, 0))
                if current < 25:
                    learned[kw] = current + 5
                    updated = True
            if updated:
                self._state["updates_count"] += 1
                self._save()

    def get_state(self) -> dict:
        with self._lock:
            return {
                "custom_terms": dict(self._state["custom_terms"]),
                "learned_probe_terms": dict(self._state["learned_probe_terms"]),
                "updates_count": self._state["updates_count"],
            }

    def evaluate_ensemble_signals(self, text: str) -> dict:
        """Compute statistical Naive-Bayes lexicon score, entropy hits, and adaptive term hits."""
        lowered = text.lower()
        tokens = re.findall(r"[a-zA-Z0-9_\-]{2,}", lowered)

        nb_score = 0
        for tok in set(tokens):
            nb_score += SENSITIVE_LEXICON_WEIGHTS.get(tok, 0)
            nb_score += BENIGN_LEXICON_WEIGHTS.get(tok, 0)
            nb_score += int(self._state["learned_probe_terms"].get(tok, 0))

        nb_score = max(0, min(60, nb_score))

        entropy_hits = detect_high_entropy_secrets(text)
        custom_hits: list[dict] = []

        with self._lock:
            for term, cfg in self._state["custom_terms"].items():
                if re.search(rf"\b{re.escape(term)}\b", lowered):
                    custom_hits.append({"term": term, "tier": cfg["tier"], "weight": cfg["weight"]})
                    cfg["hits"] = int(cfg.get("hits", 0)) + 1

        return {
            "statistical_score": nb_score,
            "entropy_hits": entropy_hits,
            "custom_hits": custom_hits,
        }


adaptive_firewall = AdaptiveFirewallEngine()
