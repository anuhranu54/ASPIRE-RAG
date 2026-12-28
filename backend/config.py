"""Configuration settings for ASPIRE-RAG backend."""

from __future__ import annotations

import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

APP_TITLE = "ASPIRE-RAG API"
APP_VERSION = "2.0.0"

HOST = os.getenv("ASPIRE_HOST", "127.0.0.1")
PORT = int(os.getenv("ASPIRE_PORT", "8000"))

MAX_UPLOAD_BYTES = int(os.getenv("ASPIRE_MAX_UPLOAD_MB", "5")) * 1024 * 1024
ALLOWED_EXTENSIONS = {"pdf", "txt"}

CHUNK_SIZE = int(os.getenv("ASPIRE_CHUNK_SIZE", "540"))
CHUNK_OVERLAP = int(os.getenv("ASPIRE_CHUNK_OVERLAP", "90"))
DEFAULT_TOP_K = int(os.getenv("ASPIRE_TOP_K", "5"))

# Threshold secret-sharing parameters (k of n)
SENSITIVE_THRESHOLD = (2, 3)
CRITICAL_THRESHOLD = (3, 5)

# Optional external OpenAI-compatible LLM settings
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "").strip()
OPENAI_BASE_URL = os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1").strip().rstrip("/")
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini").strip()
LLM_TIMEOUT_SECONDS = float(os.getenv("ASPIRE_LLM_TIMEOUT", "25.0"))

# Persistence paths
DATA_DIR = BASE_DIR / "data"
STORE_FILE = DATA_DIR / "aspire_store.json"
SAMPLE_DOC_PATH = BASE_DIR / "sample_docs" / "ASPIRE_RAG_Test_Document.txt"
