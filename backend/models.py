"""Pydantic schemas and data models for ASPIRE-RAG."""

from __future__ import annotations

from enum import Enum
from typing import Any, Literal
from pydantic import BaseModel, Field


class SensitivityLevel(str, Enum):
    PUBLIC = "PUBLIC"
    SENSITIVE = "SENSITIVE"
    CRITICAL = "CRITICAL"


class UserRole(str, Enum):
    STANDARD = "standard"
    AUDITOR = "auditor"
    ADMIN = "admin"


class SecretShareRecord(BaseModel):
    share_id: str
    share_index: int
    vault_name: str
    threshold_k: int
    total_n: int
    encrypted: bool = False
    share_payload_b64: str
    preview_hex: str


class ChunkRecord(BaseModel):
    chunk_id: str
    document_id: str
    filename: str
    chunk_index: int
    char_count: int
    word_count: int
    sensitivity: SensitivityLevel
    risk_score: int = Field(ge=0, le=100)
    detected_patterns: list[str] = Field(default_factory=list)
    reason: str
    policy_action: str
    threshold_k: int
    total_n: int
    # For retrieval indexing, we store normalized non-secret search terms + hashed/tokenized preview
    # Raw text for SENSITIVE/CRITICAL chunks is stored inside Shamir shares (and AES envelope for CRITICAL)
    search_tokens: list[str] = Field(default_factory=list)
    public_text: str | None = None
    encryption_key_b64: str | None = None
    shares: list[SecretShareRecord] = Field(default_factory=list)


class DocumentSummary(BaseModel):
    document_id: str
    filename: str
    file_type: str
    file_size: int
    char_count: int
    chunk_count: int
    uploaded_at: str
    sensitivity_summary: dict[str, int]
    total_shares: int


class DocumentDetail(DocumentSummary):
    chunks: list[dict[str, Any]]


class ChatRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=2000)
    role: UserRole = UserRole.STANDARD
    llm_mode: Literal["auto", "mock", "openai"] = "auto"
    strict_mode: bool = True
    dp_mode: bool = False
    deobfuscate: bool = True
    top_k: int = Field(default=5, ge=1, le=10)


class SourceCitation(BaseModel):
    source_number: int
    chunk_id: str
    document_id: str
    filename: str
    chunk_index: int
    similarity_score: float
    sensitivity: SensitivityLevel
    risk_score: int
    reconstruction_used: str
    shares_reconstructed: int
    total_shares: int
    excerpt: str


class VerificationResult(BaseModel):
    status: Literal["PASSED", "SANITIZED", "BLOCKED"]
    leaks_detected: int
    findings: list[str] = Field(default_factory=list)
    notes: str


class PipelineTrace(BaseModel):
    query_intent: str
    query_sensitivity: SensitivityLevel
    query_keywords: list[str]
    prompt_injection_flagged: bool
    deobfuscation_applied: list[str] = Field(default_factory=list)
    dp_mode_active: bool = False
    dp_epoch_info: dict[str, Any] | None = None
    chunks_scanned: int
    chunks_retrieved: int
    sensitivity_breakdown: dict[str, int]
    reconstructed_chunks: int
    shares_used: int
    masking_applied: bool
    llm_provider: str
    verification: VerificationResult


class AdaptiveRuleRequest(BaseModel):
    term: str = Field(..., min_length=2, max_length=80)
    tier: SensitivityLevel = SensitivityLevel.SENSITIVE
    weight: int = Field(default=35, ge=15, le=80)


class ChatResponse(BaseModel):
    answer: str
    response: str
    sources: list[SourceCitation]
    trace: PipelineTrace
    has_context: bool


class AuditLogEntry(BaseModel):
    timestamp: str
    event_type: str
    detail: str
    sensitivity: str = "INFO"
