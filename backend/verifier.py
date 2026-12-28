"""Privacy Verification Agent: scans LLM output for accidental secret or PII leakage."""

from __future__ import annotations

from .models import VerificationResult
from .privacy_agent import sanitize_output
from .query_analyzer import QueryAnalysis


def verify_and_sanitize_response(
    answer: str,
    analysis: QueryAnalysis,
) -> tuple[str, VerificationResult]:
    """Verify generated response before returning it to the user."""
    cleaned_answer, findings = sanitize_output(answer)

    if analysis.prompt_injection_flagged and findings:
        return (
            "Response blocked by Privacy Verification Agent: attempted secret exposure detected.",
            VerificationResult(
                status="BLOCKED",
                leaks_detected=len(findings),
                findings=findings,
                notes="Blocked due to combined exfiltration probe and sensitive pattern match.",
            ),
        )

    if findings:
        return (
            cleaned_answer,
            VerificationResult(
                status="SANITIZED",
                leaks_detected=len(findings),
                findings=findings,
                notes="Potential raw secret patterns were redacted prior to display.",
            ),
        )

    return (
        cleaned_answer,
        VerificationResult(
            status="PASSED",
            leaks_detected=0,
            findings=[],
            notes="No unmasked credentials, SSNs, or raw secret tokens found in output.",
        ),
    )
