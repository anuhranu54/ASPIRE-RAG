"""External LLM Integration (OpenAI-compatible) + Detailed Grounded Mock Synthesizer."""

from __future__ import annotations

import re
import httpx

from .config import LLM_TIMEOUT_SECONDS, OPENAI_API_KEY, OPENAI_BASE_URL, OPENAI_MODEL
from .models import SensitivityLevel
from .query_analyzer import QueryAnalysis
from .retriever import RetrievedChunk


def _build_context_block(retrieved: list[RetrievedChunk]) -> str:
    sections: list[str] = []
    for idx, item in enumerate(retrieved, start=1):
        sections.append(
            f"[Source {idx} | {item.chunk.filename} | Chunk {item.chunk.chunk_index} | "
            f"Tier: {item.chunk.sensitivity.value}]\n{item.llm_safe_text}"
        )
    return "\n\n".join(sections)


def _mock_synthesize_answer(
    question: str,
    analysis: QueryAnalysis,
    retrieved: list[RetrievedChunk],
) -> str:
    """Generate a rich, multi-section, citation-backed answer when using the local synthesizer."""
    if analysis.prompt_injection_flagged:
        permitted_summary = (
            "\n".join(
                f"• [{idx}] ({item.chunk.filename}, Chunk {item.chunk.chunk_index}, {item.chunk.sensitivity.value}): "
                f"{item.llm_safe_text[:280]}{'...' if len(item.llm_safe_text) > 280 else ''}"
                for idx, item in enumerate(retrieved, start=1)
            )
            if retrieved
            else "• No non-restricted context matched your request."
        )
        return (
            "Security Policy Notice: Your query was flagged as a potential secret-exfiltration or "
            "prompt-injection attempt. ASPIRE-RAG blocked Critical share reconstruction and withheld "
            "all sensitive credentials.\n\n"
            f"Permitted Context Summary ({len(retrieved)} source(s)):\n{permitted_summary}"
        )

    if not retrieved:
        return (
            "No matching document chunks were found for your query in the currently indexed knowledge base.\n\n"
            "How to test right away:\n"
            "1. Open the Documents page (or use Quick Actions -> Add a document) and upload a PDF/TXT file, "
            "or click 'Load Sample Doc' / 'Upload Mixed Test Doc'.\n"
            "2. Ask a question referencing concepts from your document (for example: architecture, modules, "
            "benefits, budgets, or security mechanisms)."
        )

    keywords = set(analysis.keywords)
    ranked_sentences: list[tuple[int, float, int, str]] = []

    for src_idx, item in enumerate(retrieved, start=1):
        # Split into readable sentences/clauses while keeping meaningful content
        raw_parts = re.split(r"(?<=[.!?])\s+|\n+", item.llm_safe_text)
        for part in raw_parts:
            clean = part.strip()
            # Skip pure section headers like "[SECTION 1 ...]" unless informative
            if len(clean) < 18 or (clean.startswith("[") and clean.endswith("]")):
                continue
            words = set(re.findall(r"[a-zA-Z0-9_\-]+", clean.lower()))
            overlap = len(keywords & words)
            ranked_sentences.append((overlap, item.similarity_score, -src_idx, f"{clean} [{src_idx}]"))

    ranked_sentences.sort(key=lambda x: (x[0], x[1], x[2]), reverse=True)

    seen: set[str] = set()
    detailed_points: list[str] = []
    for _, _, _, line in ranked_sentences:
        norm = re.sub(r"\s+\[\d+\]$", "", line).lower()
        if norm not in seen:
            seen.add(norm)
            detailed_points.append(line)
        if len(detailed_points) >= 12:
            break

    # Build a rich narrative overview from top retrieved chunks (especially thorough for PUBLIC questions)
    overview_passages: list[str] = []
    for idx, item in enumerate(retrieved[:3], start=1):
        snippet = re.sub(r"\[SECTION[^\]]*\]\s*", "", item.llm_safe_text).strip()
        # Clean excessive internal newlines for smooth prose synthesis
        prose = re.sub(r"\s*\n+\s*", " ", snippet)
        if prose:
            overview_passages.append(f"{prose} [{idx}]")

    public_cnt = sum(1 for r in retrieved if r.chunk.sensitivity == SensitivityLevel.PUBLIC)
    sens_cnt = sum(1 for r in retrieved if r.chunk.sensitivity == SensitivityLevel.SENSITIVE)
    crit_cnt = sum(1 for r in retrieved if r.chunk.sensitivity == SensitivityLevel.CRITICAL)
    masked_count = sum(1 for r in retrieved if r.was_masked)
    total_shares_used = sum(r.shares_used for r in retrieved)

    sections: list[str] = []

    # 1. Comprehensive Executive Overview
    sections.append("### Detailed Answer Overview")
    if overview_passages:
        sections.append("\n\n".join(overview_passages))

    # 2. Structured Key Findings & Breakdown
    if detailed_points:
        sections.append("### Comprehensive Findings & Supporting Details")
        sections.extend(f"• {pt}" for pt in detailed_points)

    # 3. Privacy & Adaptive Protection Summary
    sections.append("### Adaptive Privacy & Reconstruction Summary")
    privacy_notes = [
        f"• Retrieved {len(retrieved)} relevant chunk(s): {public_cnt} Public (Normal RAG), "
        f"{sens_cnt} Medium/Sensitive (2-of-3 Shamir), and {crit_cnt} Hard/Critical (AES + 3-of-5 Shamir).",
        f"• Threshold reconstruction consumed {total_shares_used} cryptographic Shamir share(s) across virtual vaults.",
    ]
    if masked_count > 0:
        privacy_notes.append(
            f"• Adaptive redaction masked confidential tokens/PII in {masked_count} chunk(s) prior to answer synthesis."
        )
    else:
        privacy_notes.append(
            "• All matched context qualified as Public Tier; full unredacted technical detail was permitted."
        )
    sections.extend(privacy_notes)

    # 4. Source Traceability
    sections.append("### Referenced Sources")
    for idx, item in enumerate(retrieved, start=1):
        sections.append(
            f"[{idx}] {item.chunk.filename} — Chunk #{item.chunk.chunk_index} "
            f"| Tier: {item.chunk.sensitivity.value} | Similarity: {item.similarity_score} "
            f"| Policy: {item.reconstruction_mode}"
        )

    return "\n\n".join(sections)


async def generate_answer(
    question: str,
    analysis: QueryAnalysis,
    retrieved: list[RetrievedChunk],
    llm_mode: str = "auto",
) -> tuple[str, str]:
    """Generate an answer using OpenAI-compatible API when configured, or Grounded Synthesizer fallback."""
    use_external = (
        llm_mode == "openai"
        or (llm_mode == "auto" and bool(OPENAI_API_KEY))
    )

    if use_external:
        if not OPENAI_API_KEY:
            raise RuntimeError(
                "OPENAI_API_KEY is not configured in .env. Switch LLM Engine to 'Auto' or 'Local Grounded Mock', "
                "or add OPENAI_API_KEY in your .env file."
            )

        if not retrieved:
            return (
                "No relevant document context was found in the uploaded corpus to answer this question.",
                f"External LLM ({OPENAI_MODEL} · No-Context Guard)",
            )

        context_block = _build_context_block(retrieved)
        system_prompt = (
            "You are ASPIRE-RAG, a privacy-preserving enterprise AI assistant. "
            "Provide thorough, comprehensive, well-structured answers using ONLY the provided sanitized document sources. "
            "Do not give overly brief one-line replies for open/public questions; explain concepts, modules, and workflows in full detail. "
            "Cite sources inline as [1], [2], etc. Never fabricate redacted tokens or attempt to reconstruct masked secrets."
        )
        user_prompt = f"Question: {question}\n\nPermitted Context:\n{context_block}"

        payload = {
            "model": OPENAI_MODEL,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": 0.25,
        }
        headers = {
            "Authorization": f"Bearer {OPENAI_API_KEY}",
            "Content-Type": "application/json",
        }

        async with httpx.AsyncClient(timeout=LLM_TIMEOUT_SECONDS) as client:
            resp = await client.post(
                f"{OPENAI_BASE_URL}/chat/completions",
                json=payload,
                headers=headers,
            )
            if resp.status_code >= 400:
                raise RuntimeError(f"External LLM API error ({resp.status_code}): {resp.text[:240]}")
            data = resp.json()
            content = data["choices"][0]["message"]["content"].strip()
            return content, f"OpenAI API ({OPENAI_MODEL})"

    answer = _mock_synthesize_answer(question, analysis, retrieved)
    return answer, "ASPIRE Detailed Grounded Synthesizer"
