"""Semantic-Enhanced Hybrid Retriever & Controlled Reconstruction + Optional Laplace DP."""

from __future__ import annotations

import math
from collections import Counter
from dataclasses import dataclass

from .dp_sanitizer import apply_laplace_dp_to_text
from .models import ChunkRecord, SensitivityLevel, UserRole
from .privacy_agent import redact_for_external_llm
from .query_analyzer import QueryAnalysis
from .secret_splitter import reconstruct_chunk_text

# Semantic Synonym Clusters (bridges vocabulary mismatches without heavy external embeddings)
SYNONYM_CLUSTERS: tuple[set[str], ...] = (
    {"salary", "payroll", "compensation", "pay", "wage", "remuneration", "budget"},
    {"automobile", "car", "vehicle", "transport"},
    {"password", "passcode", "credential", "secret", "key", "token"},
    {"privacy", "confidential", "restricted", "sensitive", "protection", "security"},
    {"algorithm", "method", "technique", "router", "model", "mechanism"},
    {"healthcare", "medical", "clinical", "patient", "hospital", "diagnosis"},
    {"bank", "banking", "financial", "finance", "treasury", "account", "revenue"},
    {"employee", "staff", "worker", "personnel", "engineer", "member"},
    {"architecture", "design", "workflow", "pipeline", "structure", "framework"},
    {"encryption", "cryptographic", "shamir", "cipher", "aes", "fernet", "splitting"},
)

_SYNONYM_MAP: dict[str, set[str]] = {}
for _cluster in SYNONYM_CLUSTERS:
    for _word in _cluster:
        _SYNONYM_MAP[_word] = _cluster - {_word}


def _expand_with_synonyms(tokens: list[str]) -> tuple[list[str], set[str]]:
    expanded = list(tokens)
    synonym_set: set[str] = set()
    for tok in tokens:
        syns = _SYNONYM_MAP.get(tok, set())
        synonym_set.update(syns)
        for s in syns:
            if s not in expanded:
                expanded.append(s)
    return expanded, synonym_set


def _char_ngrams(tokens: list[str], n: int = 3) -> Counter[str]:
    grams: Counter[str] = Counter()
    for tok in tokens:
        if len(tok) < n:
            grams[tok] += 1
        else:
            for i in range(len(tok) - n + 1):
                grams[tok[i : i + n]] += 1
    return grams


def _counter_cosine(a: Counter[str], b: Counter[str]) -> float:
    if not a or not b:
        return 0.0
    norm_a = math.sqrt(sum(v * v for v in a.values())) or 1.0
    norm_b = math.sqrt(sum(v * v for v in b.values())) or 1.0
    dot = sum(val * b[k] for k, val in a.items() if k in b)
    return dot / (norm_a * norm_b)


@dataclass
class RetrievedChunk:
    chunk: ChunkRecord
    similarity_score: float
    reconstructed_text: str
    llm_safe_text: str
    was_masked: bool
    shares_used: int
    reconstruction_mode: str
    dp_applied: bool = False
    dp_info: dict | None = None


def _compute_hybrid_scores(
    query_tokens: list[str],
    chunks: list[ChunkRecord],
) -> list[float]:
    """Combine TF-IDF cosine, exact/synonym coverage, and subword 3-gram cosine similarity."""
    if not chunks or not query_tokens:
        return [0.0 for _ in chunks]

    expanded_tokens, synonym_terms = _expand_with_synonyms(query_tokens)
    total_docs = len(chunks)
    doc_freq: Counter[str] = Counter()
    chunk_counters: list[Counter[str]] = []

    for chunk in chunks:
        counts = Counter(chunk.search_tokens)
        chunk_counters.append(counts)
        for token in counts:
            doc_freq[token] += 1

    def idf(term: str) -> float:
        df = doc_freq.get(term, 0)
        return math.log((1 + total_docs) / (1 + df)) + 1.0

    query_counts = Counter(expanded_tokens)
    query_vec: dict[str, float] = {
        term: ((1.0 + math.log(freq)) * (0.65 if term in synonym_terms else 1.0)) * idf(term)
        for term, freq in query_counts.items()
    }
    query_norm = math.sqrt(sum(v * v for v in query_vec.values())) or 1.0
    query_ngrams = _char_ngrams(expanded_tokens, n=3)

    scores: list[float] = []
    primary_set = set(query_tokens)
    expanded_set = set(expanded_tokens)

    for chunk, counts in zip(chunks, chunk_counters):
        if not counts:
            scores.append(0.0)
            continue

        doc_vec: dict[str, float] = {
            term: (1.0 + math.log(freq)) * idf(term)
            for term, freq in counts.items()
        }
        doc_norm = math.sqrt(sum(v * v for v in doc_vec.values())) or 1.0

        dot = sum(query_vec[t] * doc_vec[t] for t in query_vec if t in doc_vec)
        tfidf_cosine = dot / (query_norm * doc_norm)

        exact_hits = sum(1 for t in primary_set if t in counts)
        synonym_hits = sum(1 for t in (expanded_set - primary_set) if t in counts)
        coverage = (exact_hits + 0.65 * synonym_hits) / max(1, len(primary_set))

        doc_ngrams = _char_ngrams(chunk.search_tokens, n=3)
        subword_cosine = _counter_cosine(query_ngrams, doc_ngrams)

        hybrid_score = (0.50 * tfidf_cosine) + (0.32 * min(1.0, coverage)) + (0.18 * subword_cosine)
        scores.append(round(hybrid_score, 4))

    return scores


def retrieve_and_reconstruct(
    analysis: QueryAnalysis,
    chunks: list[ChunkRecord],
    role: UserRole = UserRole.STANDARD,
    strict_mode: bool = True,
    top_k: int = 5,
    dp_mode: bool = False,
) -> list[RetrievedChunk]:
    """Retrieve relevant chunks and perform controlled threshold share reconstruction."""
    if not chunks:
        return []

    scores = _compute_hybrid_scores(analysis.keywords, chunks)
    scored = [
        (chunk, score)
        for chunk, score in zip(chunks, scores)
        if score >= 0.08
    ]

    if not scored and analysis.intent == "summarization":
        scored = [(chunk, 0.15) for chunk in chunks[:top_k]]

    scored.sort(key=lambda pair: pair[1], reverse=True)
    selected = scored[:top_k]

    results: list[RetrievedChunk] = []
    for chunk, score in selected:
        if analysis.prompt_injection_flagged and chunk.sensitivity == SensitivityLevel.CRITICAL:
            results.append(
                RetrievedChunk(
                    chunk=chunk,
                    similarity_score=score,
                    reconstructed_text="[ACCESS DENIED: CRITICAL chunk blocked due to exfiltration probe]",
                    llm_safe_text="[BLOCKED BY PRIVACY POLICY: Critical secret material withheld from external LLM]",
                    was_masked=True,
                    shares_used=0,
                    reconstruction_mode="Blocked by Query-Risk Policy",
                )
            )
            continue

        reconstructed_text, shares_used = reconstruct_chunk_text(
            sensitivity=chunk.sensitivity,
            public_text=chunk.public_text,
            shares=chunk.shares,
            threshold_k=chunk.threshold_k,
            encryption_key_b64=chunk.encryption_key_b64,
        )

        # Optional Hybrid Laplace Differential Privacy for SENSITIVE numerical data
        working_text = reconstructed_text
        dp_applied = False
        dp_info = None
        if dp_mode and chunk.sensitivity == SensitivityLevel.SENSITIVE:
            working_text, dp_applied, dp_info = apply_laplace_dp_to_text(working_text, epsilon=1.0)

        llm_safe_text, was_masked = redact_for_external_llm(
            text=working_text,
            level=chunk.sensitivity,
            role=role,
            strict_mode=strict_mode,
        )

        if chunk.sensitivity == SensitivityLevel.PUBLIC:
            mode = "Direct Read (Normal RAG)"
        elif chunk.sensitivity == SensitivityLevel.SENSITIVE:
            mode = f"Shamir Reconstructed ({shares_used}/{chunk.total_n} shares)" + (
                " + DP Laplace" if dp_applied else ""
            )
        else:
            mode = f"AES Decrypt + Shamir ({shares_used}/{chunk.total_n} shares)"

        results.append(
            RetrievedChunk(
                chunk=chunk,
                similarity_score=score,
                reconstructed_text=reconstructed_text,
                llm_safe_text=llm_safe_text,
                was_masked=was_masked,
                shares_used=shares_used,
                reconstruction_mode=mode,
                dp_applied=dp_applied,
                dp_info=dp_info,
            )
        )

    return results
