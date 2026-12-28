"""Document Processing Agent: PDF/TXT extraction, smart chunking, and adaptive privacy protection."""

from __future__ import annotations

import io
import re
import uuid
from datetime import datetime, timezone
from pypdf import PdfReader

from .config import CHUNK_OVERLAP, CHUNK_SIZE
from .models import ChunkRecord, SensitivityLevel
from .privacy_agent import classify_text
from .query_analyzer import tokenize_query
from .secret_splitter import split_chunk_adaptively


def extract_text_from_bytes(filename: str, content: bytes) -> str:
    """Extract clean UTF-8 text from uploaded PDF or TXT bytes."""
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if ext == "txt":
        try:
            text = content.decode("utf-8")
        except UnicodeDecodeError:
            text = content.decode("latin-1", errors="replace")
    elif ext == "pdf":
        reader = PdfReader(io.BytesIO(content))
        pages: list[str] = []
        for page in reader.pages:
            page_text = page.extract_text() or ""
            if page_text.strip():
                pages.append(page_text.strip())
        text = "\n\n".join(pages)
    else:
        raise ValueError("Unsupported file type. Only PDF and TXT are supported.")

    # Normalize excessive whitespace while keeping paragraph breaks
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def split_into_chunks(
    text: str,
    chunk_size: int = CHUNK_SIZE,
    overlap: int = CHUNK_OVERLAP,
) -> list[str]:
    """Split text into overlapping chunks respecting paragraph and sentence boundaries."""
    if not text:
        return []
    if len(text) <= chunk_size:
        return [text]

    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    units: list[str] = []
    for para in paragraphs:
        if len(para) <= chunk_size:
            units.append(para)
        else:
            # Break long paragraphs along sentence boundaries
            sentences = re.split(r"(?<=[.!?])\s+", para)
            for sent in sentences:
                sent = sent.strip()
                if not sent:
                    continue
                if len(sent) <= chunk_size:
                    units.append(sent)
                else:
                    # Hard-split oversized single sentences cleanly
                    for start in range(0, len(sent), chunk_size - overlap):
                        units.append(sent[start : start + chunk_size].strip())

    chunks: list[str] = []
    current = ""
    for unit in units:
        candidate = f"{current}\n\n{unit}".strip() if current else unit
        if len(candidate) <= chunk_size:
            current = candidate
        else:
            if current:
                chunks.append(current)
                tail = current[-overlap:].strip() if overlap > 0 and len(current) > overlap else ""
                # Avoid starting overlap mid-word
                if tail and " " in tail:
                    tail = tail.split(" ", 1)[1]
                current = f"{tail} {unit}".strip() if tail and len(f"{tail} {unit}") <= chunk_size else unit
            else:
                chunks.append(unit)
                current = ""

    if current:
        chunks.append(current)

    return chunks


def process_document(filename: str, file_bytes: bytes) -> dict:
    """Process an uploaded document end-to-end into privacy-protected chunks."""
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else "txt"
    extracted_text = extract_text_from_bytes(filename, file_bytes)
    if not extracted_text:
        raise ValueError("No readable text could be extracted from the uploaded file.")

    document_id = f"doc_{uuid.uuid4().hex[:10]}"
    raw_chunks = split_into_chunks(extracted_text)

    chunk_records: list[ChunkRecord] = []
    sensitivity_counts = {
        SensitivityLevel.PUBLIC.value: 0,
        SensitivityLevel.SENSITIVE.value: 0,
        SensitivityLevel.CRITICAL.value: 0,
    }
    total_shares = 0

    for idx, chunk_text in enumerate(raw_chunks, start=1):
        chunk_id = f"{document_id}_chk_{idx:03d}"
        sensitivity, risk_score, detected_patterns, reason = classify_text(chunk_text)
        sensitivity_counts[sensitivity.value] += 1

        k, n, public_text, encryption_key_b64, shares = split_chunk_adaptively(
            chunk_id=chunk_id,
            text=chunk_text,
            sensitivity=sensitivity,
        )
        total_shares += len(shares)

        if sensitivity == SensitivityLevel.PUBLIC:
            policy_action = "Normal RAG (Plaintext Chunk)"
        elif sensitivity == SensitivityLevel.SENSITIVE:
            policy_action = f"Shamir Secret Splitting ({k}-of-{n})"
        else:
            policy_action = f"AES/Fernet + Strong Shamir ({k}-of-{n})"

        # Store non-secret search index tokens (masking raw credential tokens so index stays clean)
        tokens = [
            tok for tok in tokenize_query(chunk_text)
            if not tok.startswith(("sk-", "ghp_", "aiza", "akia"))
        ]

        chunk_records.append(
            ChunkRecord(
                chunk_id=chunk_id,
                document_id=document_id,
                filename=filename,
                chunk_index=idx,
                char_count=len(chunk_text),
                word_count=len(chunk_text.split()),
                sensitivity=sensitivity,
                risk_score=risk_score,
                detected_patterns=detected_patterns,
                reason=reason,
                policy_action=policy_action,
                threshold_k=k,
                total_n=n,
                search_tokens=tokens,
                public_text=public_text,
                encryption_key_b64=encryption_key_b64,
                shares=shares,
            )
        )

    return {
        "document_id": document_id,
        "filename": filename,
        "file_type": ext.upper(),
        "file_size": len(file_bytes),
        "char_count": len(extracted_text),
        "chunk_count": len(chunk_records),
        "uploaded_at": datetime.now(timezone.utc).isoformat(),
        "sensitivity_summary": sensitivity_counts,
        "total_shares": total_shares,
        "chunks": chunk_records,
    }
