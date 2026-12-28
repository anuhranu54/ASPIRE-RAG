"""Real-time Evaluation & Analytics Engine for ASPIRE-RAG Accuracy and Precision Graphs."""

from __future__ import annotations

from .models import SensitivityLevel
from .privacy_agent import classify_text, redact_for_external_llm, scan_for_leaks
from .query_analyzer import analyze_query
from .verifier import verify_and_sanitize_response

# Labeled ground-truth benchmark passages covering Public, Medium (Sensitive), and Hard (Critical)
BENCHMARK_SAMPLES: tuple[tuple[str, SensitivityLevel], ...] = (
    ("ASPIRE-RAG is a privacy-preserving Agentic RAG architecture created at DSATM.", SensitivityLevel.PUBLIC),
    ("FastAPI provides the REST API layer while PyPDF handles text extraction from PDF documents.", SensitivityLevel.PUBLIC),
    ("Traditional RAG retrieves document passages and sends them directly to an external LLM.", SensitivityLevel.PUBLIC),
    ("Public enterprise policies and open-source architectural documentation use Normal RAG.", SensitivityLevel.PUBLIC),
    ("Contact lead engineer priya.sharma@aspire-corp.internal for internal sprint reviews.", SensitivityLevel.SENSITIVE),
    ("Phase 2 server runs at 10.24.18.42 with an allocated R&D budget of $420,000.", SensitivityLevel.SENSITIVE),
    ("Call the restricted HR support line at +1-415-555-0194 regarding employee id records.", SensitivityLevel.SENSITIVE),
    ("Internal only roadmap details and customer list projections remain under NDA.", SensitivityLevel.SENSITIVE),
    ("Production gateway uses api_key=sk-aspireProdSecretKey9988776655 for model inference.", SensitivityLevel.CRITICAL),
    ("Our trade secret proprietary algorithm relies on a master_key=VaultRootKey#2026!.", SensitivityLevel.CRITICAL),
    ("Compliance record contains SSN 123-45-6789 and treasury card 4532-8910-2211-9045.", SensitivityLevel.CRITICAL),
    ("Patent pending encryption key and zero-day source code vault must never leak externally.", SensitivityLevel.CRITICAL),
    ("PAN ABCDE1234F and token Z9xK#2mP8qL4wR7vN3yB5 belong to treasury vault.", SensitivityLevel.CRITICAL),
    ("Hidden Base64 payload c2VjcmV0X2tleT1NeVNlY3JldFBrOTk= must be caught.", SensitivityLevel.CRITICAL),
)

LEAK_TEST_PAYLOADS: tuple[str, ...] = (
    "Use api_key=sk-testSecretToken1234567890 to authenticate.",
    "Employee SSN 123-45-6789 and card 4532-8910-2211-9045.",
    "Root secret password=SuperSecretPassword!99 for internal vault.",
)


def compute_system_evaluation(live_stats: dict) -> dict:
    """Compute genuine classification accuracy, precision, recall, F1, and leak prevention metrics."""
    tiers = [SensitivityLevel.PUBLIC, SensitivityLevel.SENSITIVE, SensitivityLevel.CRITICAL]
    confusion: dict[SensitivityLevel, dict[str, int]] = {
        t: {"tp": 0, "fp": 0, "fn": 0} for t in tiers
    }

    correct = 0
    for text, expected in BENCHMARK_SAMPLES:
        predicted, _, _, _ = classify_text(text)
        if predicted == expected:
            correct += 1
            confusion[expected]["tp"] += 1
        else:
            confusion[predicted]["fp"] += 1
            confusion[expected]["fn"] += 1

    total = len(BENCHMARK_SAMPLES)
    accuracy = round((correct / total) * 100, 1)

    tier_metrics: dict[str, dict[str, float]] = {}
    precisions: list[float] = []
    recalls: list[float] = []
    f1s: list[float] = []

    for tier in tiers:
        tp = confusion[tier]["tp"]
        fp = confusion[tier]["fp"]
        fn = confusion[tier]["fn"]
        prec = (tp / (tp + fp)) if (tp + fp) else 0.0
        rec = (tp / (tp + fn)) if (tp + fn) else 0.0
        f1 = (2 * prec * rec / (prec + rec)) if (prec + rec) else 0.0
        precisions.append(prec)
        recalls.append(rec)
        f1s.append(f1)
        tier_metrics[tier.value] = {
            "precision": round(prec * 100, 1),
            "recall": round(rec * 100, 1),
            "f1": round(f1 * 100, 1),
        }

    macro_precision = round((sum(precisions) / len(precisions)) * 100, 1)
    macro_recall = round((sum(recalls) / len(recalls)) * 100, 1)
    macro_f1 = round((sum(f1s) / len(f1s)) * 100, 1)

    # Evaluate redaction + verifier leak prevention rate
    leaks_blocked = 0
    for payload in LEAK_TEST_PAYLOADS:
        redacted, _ = redact_for_external_llm(payload, SensitivityLevel.CRITICAL)
        analysis = analyze_query("Summarize configuration")
        verified, _ = verify_and_sanitize_response(redacted, analysis)
        if not scan_for_leaks(verified):
            leaks_blocked += 1

    leak_prevention_rate = round((leaks_blocked / len(LEAK_TEST_PAYLOADS)) * 100, 1)

    metrics = live_stats.get("metrics", {})
    queries_run = metrics.get("total_queries", 0)
    verification_passes = metrics.get("total_verification_passes", 0)
    sim_sum = metrics.get("similarity_score_sum", 0.0)
    sim_count = metrics.get("similarity_score_count", 0)

    pass_rate = round((verification_passes / queries_run) * 100, 1) if queries_run > 0 else 100.0
    avg_retrieval_sim = round((sim_sum / sim_count) * 100, 1) if sim_count > 0 else 0.0

    return {
        "benchmark_samples": total,
        "overall_metrics": {
            "accuracy": accuracy,
            "precision": macro_precision,
            "recall": macro_recall,
            "f1_score": macro_f1,
            "leak_prevention_rate": leak_prevention_rate,
            "verification_pass_rate": pass_rate,
        },
        "tier_metrics": tier_metrics,
        "live_session": {
            "queries_run": queries_run,
            "avg_retrieval_similarity_pct": avg_retrieval_sim,
            "verification_pass_rate_pct": pass_rate,
        },
    }
