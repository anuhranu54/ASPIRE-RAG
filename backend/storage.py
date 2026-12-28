"""Thread-safe JSON persistence store for ASPIRE-RAG documents, shares, and audit logs."""

from __future__ import annotations

import json
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .config import DATA_DIR, STORE_FILE
from .models import AuditLogEntry, ChunkRecord, SensitivityLevel


class AspireStore:
    """Persists documents, adaptive secret shares, and security audit logs to disk."""

    def __init__(self, store_path: Path = STORE_FILE) -> None:
        self._path = store_path
        self._lock = threading.RLock()
        self._data: dict[str, Any] = {
            "documents": {},
            "audit_logs": [],
            "metrics": {
                "total_queries": 0,
                "total_reconstructions": 0,
                "total_leaks_prevented": 0,
                "total_verification_passes": 0,
                "similarity_score_sum": 0.0,
                "similarity_score_count": 0,
            },
        }
        self._load()

    def _load(self) -> None:
        with self._lock:
            if not self._path.exists():
                return
            try:
                raw = json.loads(self._path.read_text(encoding="utf-8"))
                if isinstance(raw, dict):
                    self._data["documents"] = raw.get("documents", {})
                    self._data["audit_logs"] = raw.get("audit_logs", [])
                    loaded_metrics = raw.get("metrics", {})
                    self._data["metrics"] = {
                        "total_queries": loaded_metrics.get("total_queries", 0),
                        "total_reconstructions": loaded_metrics.get("total_reconstructions", 0),
                        "total_leaks_prevented": loaded_metrics.get("total_leaks_prevented", 0),
                        "total_verification_passes": loaded_metrics.get("total_verification_passes", 0),
                        "similarity_score_sum": loaded_metrics.get("similarity_score_sum", 0.0),
                        "similarity_score_count": loaded_metrics.get("similarity_score_count", 0),
                    }
            except (json.JSONDecodeError, OSError):
                pass

    def _save(self) -> None:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        tmp_path = self._path.with_suffix(".tmp")
        tmp_path.write_text(
            json.dumps(self._data, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        tmp_path.replace(self._path)

    def add_document(self, doc_dict: dict[str, Any]) -> None:
        with self._lock:
            serializable_chunks = [
                c.model_dump(mode="json") if isinstance(c, ChunkRecord) else c
                for c in doc_dict["chunks"]
            ]
            stored = {**doc_dict, "chunks": serializable_chunks}
            self._data["documents"][doc_dict["document_id"]] = stored
            self._append_audit(
                event_type="DOCUMENT_INGESTED",
                detail=(
                    f"Processed '{doc_dict['filename']}' into {doc_dict['chunk_count']} chunks "
                    f"({doc_dict['total_shares']} Shamir shares generated)."
                ),
                sensitivity="INFO",
            )
            self._save()

    def list_documents(self) -> list[dict[str, Any]]:
        with self._lock:
            docs = list(self._data["documents"].values())
            docs.sort(key=lambda d: d.get("uploaded_at", ""), reverse=True)
            return [
                {
                    "document_id": d["document_id"],
                    "filename": d["filename"],
                    "file_type": d["file_type"],
                    "file_size": d["file_size"],
                    "char_count": d["char_count"],
                    "chunk_count": d["chunk_count"],
                    "uploaded_at": d["uploaded_at"],
                    "sensitivity_summary": d["sensitivity_summary"],
                    "total_shares": d["total_shares"],
                }
                for d in docs
            ]

    def get_document(self, document_id: str) -> dict[str, Any] | None:
        with self._lock:
            return self._data["documents"].get(document_id)

    def delete_document(self, document_id: str) -> bool:
        with self._lock:
            doc = self._data["documents"].pop(document_id, None)
            if not doc:
                return False
            self._append_audit(
                event_type="DOCUMENT_DELETED",
                detail=f"Removed '{doc['filename']}' ({document_id}) and purged its share vaults.",
                sensitivity="INFO",
            )
            self._save()
            return True

    def get_all_chunks(self) -> list[ChunkRecord]:
        with self._lock:
            chunks: list[ChunkRecord] = []
            for doc in self._data["documents"].values():
                for raw_chunk in doc.get("chunks", []):
                    chunks.append(ChunkRecord.model_validate(raw_chunk))
            return chunks

    def record_query_event(
        self,
        question: str,
        reconstructed_count: int,
        leaks_prevented: int,
        query_sensitivity: str,
        verification_status: str,
        similarity_scores: list[float] | None = None,
    ) -> None:
        with self._lock:
            metrics = self._data["metrics"]
            metrics["total_queries"] += 1
            metrics["total_reconstructions"] += reconstructed_count
            metrics["total_leaks_prevented"] += leaks_prevented
            if verification_status == "PASSED":
                metrics["total_verification_passes"] += 1
            if similarity_scores:
                metrics["similarity_score_sum"] += float(sum(similarity_scores))
                metrics["similarity_score_count"] += len(similarity_scores)

            preview = question if len(question) <= 75 else f"{question[:72]}..."
            self._append_audit(
                event_type=f"QUERY_{verification_status}",
                detail=(
                    f"Query '{preview}' | Risk: {query_sensitivity} | "
                    f"Reconstructed {reconstructed_count} chunk(s) | Verification: {verification_status}"
                ),
                sensitivity=query_sensitivity,
            )
            self._save()

    def _append_audit(self, event_type: str, detail: str, sensitivity: str = "INFO") -> None:
        entry = AuditLogEntry(
            timestamp=datetime.now(timezone.utc).isoformat(),
            event_type=event_type,
            detail=detail,
            sensitivity=sensitivity,
        ).model_dump()
        logs: list[dict[str, Any]] = self._data["audit_logs"]
        logs.insert(0, entry)
        del logs[60:]

    def get_audit_logs(self, limit: int = 25) -> list[dict[str, Any]]:
        with self._lock:
            return list(self._data["audit_logs"][:limit])

    def clear_audit_logs(self) -> None:
        with self._lock:
            self._data["audit_logs"] = []
            self._save()

    def get_document_workloads(self) -> list[dict[str, Any]]:
        """Return per-document Public, Medium (Sensitive), and Hard (Critical) chunk & word workloads."""
        with self._lock:
            docs = list(self._data["documents"].values())
            docs.sort(key=lambda d: d.get("uploaded_at", ""), reverse=True)
            workloads: list[dict[str, Any]] = []
            for doc in docs:
                public_chunks = 0
                medium_chunks = 0
                hard_chunks = 0
                public_words = 0
                medium_words = 0
                hard_words = 0

                for ch in doc.get("chunks", []):
                    tier = ch.get("sensitivity", "PUBLIC")
                    words = int(ch.get("word_count", 0))
                    if tier == SensitivityLevel.CRITICAL.value:
                        hard_chunks += 1
                        hard_words += words
                    elif tier == SensitivityLevel.SENSITIVE.value:
                        medium_chunks += 1
                        medium_words += words
                    else:
                        public_chunks += 1
                        public_words += words

                workloads.append({
                    "document_id": doc["document_id"],
                    "filename": doc["filename"],
                    "total_chunks": doc.get("chunk_count", 0),
                    "total_shares": doc.get("total_shares", 0),
                    "public_chunks": public_chunks,
                    "medium_sensitive_chunks": medium_chunks,
                    "hard_critical_chunks": hard_chunks,
                    "public_words": public_words,
                    "medium_sensitive_words": medium_words,
                    "hard_critical_words": hard_words,
                })
            return workloads

    def get_stats(self) -> dict[str, Any]:
        with self._lock:
            docs = list(self._data["documents"].values())
            tier_counts = {
                SensitivityLevel.PUBLIC.value: 0,
                SensitivityLevel.SENSITIVE.value: 0,
                SensitivityLevel.CRITICAL.value: 0,
            }
            total_chunks = 0
            total_shares = 0
            for doc in docs:
                total_chunks += doc.get("chunk_count", 0)
                total_shares += doc.get("total_shares", 0)
                summary = doc.get("sensitivity_summary", {})
                for tier in tier_counts:
                    tier_counts[tier] += summary.get(tier, 0)

            return {
                "document_count": len(docs),
                "chunk_count": total_chunks,
                "total_shares": total_shares,
                "sensitivity_breakdown": tier_counts,
                "metrics": dict(self._data["metrics"]),
            }
