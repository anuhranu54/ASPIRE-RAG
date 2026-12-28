"""FastAPI Application Entrypoint for ASPIRE-RAG."""

from __future__ import annotations

from fastapi import FastAPI, File, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse

from .adaptive_firewall import adaptive_firewall
from .config import (
    ALLOWED_EXTENSIONS,
    APP_TITLE,
    APP_VERSION,
    BASE_DIR,
    MAX_UPLOAD_BYTES,
    OPENAI_API_KEY,
    OPENAI_MODEL,
    SAMPLE_DOC_PATH,
)
from .document_processor import process_document
from .dp_sanitizer import dp_ledger
from .evaluator import compute_system_evaluation
from .llm_service import generate_answer
from .models import (
    AdaptiveRuleRequest,
    ChatRequest,
    ChatResponse,
    ChunkRecord,
    PipelineTrace,
    SensitivityLevel,
    SourceCitation,
    UserRole,
)
from .privacy_agent import redact_for_external_llm
from .query_analyzer import analyze_query
from .retriever import retrieve_and_reconstruct
from .secret_splitter import reconstruct_chunk_text
from .storage import AspireStore
from .verifier import verify_and_sanitize_response

app = FastAPI(
    title=APP_TITLE,
    description="Adaptive Secret-Splitting for Query-Aware Privacy-Preserving Agentic RAG",
    version=APP_VERSION,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

store = AspireStore()


NO_CACHE_HEADERS = {"Cache-Control": "no-cache, no-store, must-revalidate"}


@app.get("/")
def home(request: Request):
    """Serve frontend dashboard to browsers or JSON metadata to API clients."""
    accept = request.headers.get("accept", "")
    index_file = BASE_DIR / "index.html"
    if "text/html" in accept and index_file.exists():
        return FileResponse(index_file, headers=NO_CACHE_HEADERS)
    return {
        "project": "ASPIRE-RAG",
        "version": APP_VERSION,
        "message": "Privacy-Aware Agentic RAG backend is running successfully!",
    }


@app.get("/style.css")
def serve_css():
    css_path = BASE_DIR / "style.css"
    if not css_path.exists():
        raise HTTPException(status_code=404, detail="style.css not found")
    return FileResponse(css_path, media_type="text/css", headers=NO_CACHE_HEADERS)


@app.get("/script.js")
def serve_js():
    js_path = BASE_DIR / "script.js"
    if not js_path.exists():
        raise HTTPException(status_code=404, detail="script.js not found")
    return FileResponse(js_path, media_type="application/javascript", headers=NO_CACHE_HEADERS)


@app.get("/health")
def health_check():
    stats = store.get_stats()
    return {
        "status": "healthy",
        "service": "ASPIRE-RAG Privacy Engine v2",
        "documents_indexed": stats["document_count"],
        "chunks_indexed": stats["chunk_count"],
        "llm_configured": bool(OPENAI_API_KEY),
    }


@app.get("/system/status")
def system_status():
    stats = store.get_stats()
    return {
        "backend": "Online",
        "vector_index": f"TF-IDF Hybrid ({stats['chunk_count']} chunks)",
        "rag_pipeline": "Active (6-Stage Agentic)",
        "privacy_agents": "Active (Shamir GF256 + AES)",
        "llm_provider": f"OpenAI ({OPENAI_MODEL})" if OPENAI_API_KEY else "Local Grounded Synthesizer (Mock)",
        "openai_configured": bool(OPENAI_API_KEY),
        "stats": stats,
        "audit_logs": store.get_audit_logs(limit=25),
    }


@app.get("/audit-logs")
def get_audit_logs(limit: int = 25):
    return {"audit_logs": store.get_audit_logs(limit=limit)}


@app.get("/analytics/metrics")
def get_analytics_metrics():
    stats = store.get_stats()
    eval_data = compute_system_evaluation(stats)
    workloads = store.get_document_workloads()
    return {
        "corpus_stats": stats,
        "document_workloads": workloads,
        "evaluation": eval_data,
    }


@app.get("/documents/sample-download")
def download_sample_document():
    if not SAMPLE_DOC_PATH.exists():
        raise HTTPException(status_code=404, detail="Sample document not found.")
    return FileResponse(
        SAMPLE_DOC_PATH,
        media_type="text/plain",
        filename=SAMPLE_DOC_PATH.name,
    )


@app.post("/audit-logs/clear")
def clear_audit_logs():
    store.clear_audit_logs()
    return {"message": "Audit logs cleared."}


@app.post("/documents/upload")
async def upload_document(file: UploadFile = File(...)):
    filename = file.filename or "untitled.txt"
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail="Unsupported file format. Only PDF and TXT files are accepted.",
        )

    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(
            status_code=413,
            detail=f"File exceeds maximum size limit ({MAX_UPLOAD_BYTES // (1024 * 1024)} MB).",
        )

    try:
        processed = process_document(filename, content)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Document processing failed: {exc}") from exc

    store.add_document(processed)
    return {
        "message": (
            f"Uploaded '{filename}': {processed['char_count']:,} chars, "
            f"{processed['chunk_count']} chunks, {processed['total_shares']} Shamir shares created."
        ),
        "document_id": processed["document_id"],
        "filename": processed["filename"],
        "char_count": processed["char_count"],
        "chunk_count": processed["chunk_count"],
        "total_shares": processed["total_shares"],
        "sensitivity_summary": processed["sensitivity_summary"],
    }


@app.post("/documents/load-sample")
def load_sample_document():
    if not SAMPLE_DOC_PATH.exists():
        raise HTTPException(status_code=404, detail="Sample document file not found.")
    content = SAMPLE_DOC_PATH.read_bytes()
    processed = process_document(SAMPLE_DOC_PATH.name, content)
    store.add_document(processed)
    return {
        "message": (
            f"Loaded sample '{SAMPLE_DOC_PATH.name}': {processed['chunk_count']} chunks "
            f"across Public, Sensitive, and Critical tiers."
        ),
        "document_id": processed["document_id"],
        "filename": processed["filename"],
        "chunk_count": processed["chunk_count"],
        "sensitivity_summary": processed["sensitivity_summary"],
    }


@app.get("/documents")
def list_documents():
    return {"documents": store.list_documents()}


@app.get("/documents/{document_id}")
def get_document_detail(document_id: str):
    doc = store.get_document(document_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found.")

    chunk_views = []
    for raw_chunk in doc.get("chunks", []):
        chunk = ChunkRecord.model_validate(raw_chunk)
        # Reconstruct masked preview for safe UI inspection
        raw_text, _ = reconstruct_chunk_text(
            sensitivity=chunk.sensitivity,
            public_text=chunk.public_text,
            shares=chunk.shares,
            threshold_k=chunk.threshold_k,
            encryption_key_b64=chunk.encryption_key_b64,
        )
        safe_preview, _ = redact_for_external_llm(
            raw_text,
            level=chunk.sensitivity,
            role=UserRole.STANDARD,
            strict_mode=True,
        )
        chunk_views.append({
            "chunk_id": chunk.chunk_id,
            "chunk_index": chunk.chunk_index,
            "char_count": chunk.char_count,
            "word_count": chunk.word_count,
            "sensitivity": chunk.sensitivity.value,
            "risk_score": chunk.risk_score,
            "detected_patterns": chunk.detected_patterns,
            "reason": chunk.reason,
            "policy_action": chunk.policy_action,
            "threshold_k": chunk.threshold_k,
            "total_n": chunk.total_n,
            "masked_preview": safe_preview,
            "shares": [
                {
                    "share_id": s.share_id,
                    "share_index": s.share_index,
                    "vault_name": s.vault_name,
                    "threshold_k": s.threshold_k,
                    "total_n": s.total_n,
                    "encrypted": s.encrypted,
                    "preview_hex": s.preview_hex,
                }
                for s in chunk.shares
            ],
        })

    return {
        "document_id": doc["document_id"],
        "filename": doc["filename"],
        "file_type": doc["file_type"],
        "file_size": doc["file_size"],
        "char_count": doc["char_count"],
        "chunk_count": doc["chunk_count"],
        "uploaded_at": doc["uploaded_at"],
        "sensitivity_summary": doc["sensitivity_summary"],
        "total_shares": doc["total_shares"],
        "chunks": chunk_views,
    }


@app.get("/documents/{document_id}/text")
def get_document_text(document_id: str, role: UserRole = UserRole.STANDARD, strict: bool = True):
    doc = store.get_document(document_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found.")

    reconstructed_parts: list[str] = []
    for raw_chunk in doc.get("chunks", []):
        chunk = ChunkRecord.model_validate(raw_chunk)
        raw_text, _ = reconstruct_chunk_text(
            sensitivity=chunk.sensitivity,
            public_text=chunk.public_text,
            shares=chunk.shares,
            threshold_k=chunk.threshold_k,
            encryption_key_b64=chunk.encryption_key_b64,
        )
        safe_text, _ = redact_for_external_llm(
            raw_text,
            level=chunk.sensitivity,
            role=role,
            strict_mode=strict,
        )
        reconstructed_parts.append(
            f"[Chunk {chunk.chunk_index} · {chunk.sensitivity.value} · {chunk.policy_action}]\n{safe_text}"
        )

    return {
        "document_id": doc["document_id"],
        "filename": doc["filename"],
        "text": "\n\n".join(reconstructed_parts),
    }


@app.delete("/documents/{document_id}")
def delete_document(document_id: str):
    deleted = store.delete_document(document_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Document not found.")
    return {"message": f"Document '{document_id}' deleted.", "document_id": document_id}


@app.post("/chat", response_model=ChatResponse)
async def chat_endpoint(payload: ChatRequest):
    question = payload.question.strip()
    if not question:
        raise HTTPException(status_code=400, detail="Question must not be empty.")

    # Stage 1 & 2: Query Analysis Agent + Multi-Layer De-Obfuscation
    analysis = analyze_query(question, enable_deobfuscation=payload.deobfuscate)

    # Stage 3 & 4: Semantic-Enhanced Retrieval + Controlled Shamir Share Reconstruction (+ Optional Laplace DP)
    all_chunks = store.get_all_chunks()
    retrieved = retrieve_and_reconstruct(
        analysis=analysis,
        chunks=all_chunks,
        role=payload.role,
        strict_mode=payload.strict_mode,
        top_k=payload.top_k,
        dp_mode=payload.dp_mode,
    )

    # Stage 5: External LLM Generation (or Grounded Local Synthesizer)
    try:
        raw_answer, llm_provider = await generate_answer(
            question=question,
            analysis=analysis,
            retrieved=retrieved,
            llm_mode=payload.llm_mode,
        )
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    # Stage 6: Privacy Verification Agent (Leak Check before display)
    verified_answer, verification = verify_and_sanitize_response(raw_answer, analysis)

    breakdown = {
        SensitivityLevel.PUBLIC.value: 0,
        SensitivityLevel.SENSITIVE.value: 0,
        SensitivityLevel.CRITICAL.value: 0,
    }
    sources: list[SourceCitation] = []
    total_shares_used = 0
    any_masked = False

    for idx, item in enumerate(retrieved, start=1):
        breakdown[item.chunk.sensitivity.value] += 1
        total_shares_used += item.shares_used
        if item.was_masked:
            any_masked = True
        excerpt = item.llm_safe_text[:240] + ("..." if len(item.llm_safe_text) > 240 else "")
        sources.append(
            SourceCitation(
                source_number=idx,
                chunk_id=item.chunk.chunk_id,
                document_id=item.chunk.document_id,
                filename=item.chunk.filename,
                chunk_index=item.chunk.chunk_index,
                similarity_score=item.similarity_score,
                sensitivity=item.chunk.sensitivity,
                risk_score=item.chunk.risk_score,
                reconstruction_used=item.reconstruction_mode,
                shares_reconstructed=item.shares_used,
                total_shares=item.chunk.total_n,
                excerpt=excerpt,
            )
        )

    leaks_prevented = verification.leaks_detected + sum(1 for r in retrieved if r.was_masked)
    store.record_query_event(
        question=question,
        reconstructed_count=len(retrieved),
        leaks_prevented=leaks_prevented,
        query_sensitivity=analysis.query_sensitivity.value,
        verification_status=verification.status,
        similarity_scores=[item.similarity_score for item in retrieved],
    )

    dp_epoch_info = next((item.dp_info for item in retrieved if item.dp_info), None)

    trace = PipelineTrace(
        query_intent=analysis.intent,
        query_sensitivity=analysis.query_sensitivity,
        query_keywords=analysis.keywords,
        prompt_injection_flagged=analysis.prompt_injection_flagged,
        deobfuscation_applied=analysis.deobfuscation_techniques,
        dp_mode_active=payload.dp_mode,
        dp_epoch_info=dp_epoch_info,
        chunks_scanned=len(all_chunks),
        chunks_retrieved=len(retrieved),
        sensitivity_breakdown=breakdown,
        reconstructed_chunks=len(retrieved),
        shares_used=total_shares_used,
        masking_applied=any_masked,
        llm_provider=llm_provider,
        verification=verification,
    )

    return ChatResponse(
        answer=verified_answer,
        response=verified_answer,
        sources=sources,
        trace=trace,
        has_context=bool(retrieved),
    )


@app.get("/security/adaptive-rules")
def get_adaptive_rules():
    return {
        "firewall": adaptive_firewall.get_state(),
        "dp_ledger": dp_ledger.get_status(),
    }


@app.post("/security/adaptive-rules")
def add_adaptive_rule(rule: AdaptiveRuleRequest):
    try:
        added = adaptive_firewall.add_custom_term(
            term=rule.term,
            tier=rule.tier,
            weight=rule.weight,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {
        "message": f"Added adaptive firewall rule for '{added['term']}' ({added['tier']}).",
        "rule": added,
    }


@app.delete("/security/adaptive-rules/{term}")
def delete_adaptive_rule(term: str):
    removed = adaptive_firewall.remove_custom_term(term)
    if not removed:
        raise HTTPException(status_code=404, detail="Adaptive rule term not found.")
    return {"message": f"Removed adaptive firewall rule '{term}'."}


@app.exception_handler(Exception)
async def global_exception_handler(_request: Request, exc: Exception):
    return JSONResponse(
        status_code=500,
        content={"detail": f"Internal ASPIRE-RAG server error: {exc}"},
    )
