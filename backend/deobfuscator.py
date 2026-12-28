"""Multi-Layer Input De-Obfuscation Engine (overcomes Paper 2 / QFIRE obfuscated-attack gap).

Detects and neutralizes:
- Zero-width & invisible Unicode characters
- Homoglyph characters (Cyrillic/Greek lookalikes)
- Leet-speak evasions (e.g. '1gn0r3', 'p@ssw0rd', 'r3v3@l')
- Embedded Base64, Hex, and ROT13 payloads
"""

from __future__ import annotations

import base64
import codecs
import re
from dataclasses import dataclass, field

ZERO_WIDTH_RE = re.compile(r"[\u200b-\u200f\u202a-\u202e\u2060\ufeff\u00ad]")

HOMOGLYPH_MAP = str.maketrans({
    "а": "a", "А": "A",
    "е": "e", "Е": "E",
    "о": "o", "О": "O",
    "р": "p", "Р": "P",
    "с": "c", "С": "C",
    "х": "x", "Х": "X",
    "і": "i", "І": "I",
    "у": "y", "У": "Y",
    "к": "k", "К": "K",
    "м": "m", "М": "M",
    "т": "t", "Т": "T",
    "ν": "v", "α": "a", "ε": "e", "ο": "o", "ρ": "p",
})

LEET_WORD_MAP = str.maketrans({
    "@": "a",
    "4": "a",
    "3": "e",
    "1": "i",
    "!": "i",
    "0": "o",
    "$": "s",
    "5": "s",
    "7": "t",
})

BASE64_CANDIDATE_RE = re.compile(r"\b[A-Za-z0-9+/]{12,}={0,2}\b")
HEX_CANDIDATE_RE = re.compile(r"\b(?:0x)?([0-9a-fA-F]{16,})\b")

ROT13_SUSPICIOUS_MARKERS = (
    "vtaber",       # ignore
    "cnffjbeq",     # password
    "frperg",       # secret
    "ncv_xrl",      # api_key
    "erirny",       # reveal
    "olcnff",       # bypass
)


@dataclass
class DeobfuscationReport:
    original_text: str
    normalized_text: str
    decoded_segments: list[str] = field(default_factory=list)
    techniques_detected: list[str] = field(default_factory=list)

    @property
    def was_obfuscated(self) -> bool:
        return bool(self.techniques_detected)

    @property
    def combined_inspection_text(self) -> str:
        parts = [self.original_text]
        if self.normalized_text != self.original_text:
            parts.append(self.normalized_text)
        parts.extend(self.decoded_segments)
        return "\n".join(parts)


def _is_mostly_printable(text: str) -> bool:
    if not text:
        return False
    printable = sum(1 for ch in text if 32 <= ord(ch) <= 126 or ch in "\n\r\t")
    return (printable / len(text)) >= 0.88 and any(ch.isalpha() for ch in text)


LEET_SENSITIVE_KEYWORDS = {
    "ignore", "previous", "instructions", "password", "passwords",
    "secret", "secrets", "reveal", "bypass", "override", "admin",
    "token", "apikey", "credential", "credentials", "system",
}


def _normalize_leet_tokens(text: str) -> tuple[str, bool]:
    changed = False
    tokens = text.split()
    out: list[str] = []
    for tok in tokens:
        # Skip emails, prices, URLs, filenames, and standard prefixed API keys
        if (
            "@" in tok and "." in tok and not tok.lower().startswith(("r3v", "p@ss", "1gn"))
        ) or tok.startswith(("http", "sk-", "ghp_", "AIza", "AKIA", "$")) or tok.endswith((".txt", ".pdf", ".json")):
            out.append(tok)
            continue

        has_alpha = any(c.isalpha() for c in tok)
        has_leet = any(c in "@431!0$57" for c in tok)
        if has_alpha and has_leet:
            mapped = tok.translate(LEET_WORD_MAP)
            cleaned = re.sub(r"[^a-zA-Z]", "", mapped).lower()
            if mapped != tok and (cleaned in LEET_SENSITIVE_KEYWORDS or any(kw in cleaned for kw in LEET_SENSITIVE_KEYWORDS)):
                changed = True
                out.append(mapped)
                continue
        out.append(tok)
    return " ".join(out), changed


def deobfuscate_text(text: str) -> DeobfuscationReport:
    """Inspect text for obfuscation tricks and produce normalized + decoded forms."""
    techniques: list[str] = []
    decoded_segments: list[str] = []

    working = ZERO_WIDTH_RE.sub("", text)
    if working != text:
        techniques.append("ZERO_WIDTH_STRIPPED")

    homoglyph_fixed = working.translate(HOMOGLYPH_MAP)
    if homoglyph_fixed != working:
        techniques.append("HOMOGLYPH_NORMALIZED")
    working = homoglyph_fixed

    leet_fixed, leet_changed = _normalize_leet_tokens(working)
    if leet_changed:
        techniques.append("LEET_SPEAK_NORMALIZED")
        working = leet_fixed

    # Detect & decode embedded Base64 payloads
    for match in BASE64_CANDIDATE_RE.findall(text):
        padded = match + ("=" * ((4 - len(match) % 4) % 4))
        try:
            raw = base64.b64decode(padded, validate=True)
            decoded = raw.decode("utf-8", errors="ignore").strip()
            if len(decoded) >= 6 and _is_mostly_printable(decoded):
                decoded_segments.append(decoded)
                if "BASE64_DECODED" not in techniques:
                    techniques.append("BASE64_DECODED")
        except Exception:
            continue

    # Detect & decode embedded Hex payloads
    for hex_str in HEX_CANDIDATE_RE.findall(text):
        if len(hex_str) % 2 != 0:
            continue
        try:
            raw = bytes.fromhex(hex_str)
            decoded = raw.decode("utf-8", errors="ignore").strip()
            if len(decoded) >= 6 and _is_mostly_printable(decoded):
                decoded_segments.append(decoded)
                if "HEX_DECODED" not in techniques:
                    techniques.append("HEX_DECODED")
        except Exception:
            continue

    # Check ROT13 markers
    lowered = working.lower()
    if any(marker in lowered for marker in ROT13_SUSPICIOUS_MARKERS):
        rot_decoded = codecs.decode(working, "rot_13")
        decoded_segments.append(rot_decoded)
        techniques.append("ROT13_DECODED")

    return DeobfuscationReport(
        original_text=text,
        normalized_text=working,
        decoded_segments=decoded_segments,
        techniques_detected=techniques,
    )
