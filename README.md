# ASPIRE-RAG

**Adaptive Secret-Splitting for Query-Aware Privacy-Preserving Agentic Retrieval-Augmented Generation**

Department of Information Science and Engineering, DSATM (2026–2027)

## Project Structure (VS Code Editable)

```text
ASPIRE-RAG/
├── index.html                        # Cybersecurity dashboard UI
├── style.css                         # Dark charcoal + neon green styling
├── script.js                         # Interactive frontend logic, modal & pipeline trace
├── requirements.txt                  # Python dependencies
├── .env.example                      # Optional OpenAI / server environment config
├── .vscode/
│   ├── launch.json                   # F5 Run/Debug profiles for FastAPI & Pytest
│   └── settings.json                 # VS Code workspace Python test settings
├── backend/
│   ├── main.py                       # FastAPI endpoints & static web serving
│   ├── config.py                     # Settings & thresholds
│   ├── models.py                     # Pydantic schemas
│   ├── document_processor.py         # PDF/TXT extraction & overlapping chunking
│   ├── query_analyzer.py             # Query intent, keywords & injection detection
│   ├── privacy_agent.py              # Risk scoring (PUBLIC / SENSITIVE / CRITICAL) & redaction
│   ├── secret_splitter.py            # GF(256) Shamir Secret Sharing + Fernet AES envelope
│   ├── retriever.py                  # TF-IDF hybrid retrieval & controlled reconstruction
│   ├── llm_service.py                # OpenAI-compatible API + Grounded Mock Synthesizer
│   ├── verifier.py                   # Output leak-verification & sanitization agent
│   └── storage.py                    # Thread-safe JSON store (data/aspire_store.json)
├── sample_docs/
│   └── ASPIRE_RAG_Test_Document.txt  # Multi-tier demo document (Public/Sensitive/Critical)
└── tests/
    └── test_pipeline.py              # End-to-end automated test suite
```

## Running in VS Code

1. Open the `ASPIRE-RAG` folder in VS Code.
2. Install dependencies (already installed in your Python 3.14 environment, or run):
   ```powershell
   pip install -r requirements.txt
   ```
3. Start the backend server (press **F5** in VS Code or run in terminal):
   ```powershell
   python -m uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000
   ```
4. Open `http://127.0.0.1:8000` in your browser (or open `index.html` with VS Code Live Server while the backend runs on port `8000`).
5. Optional: Copy `.env.example` to `.env` and add `OPENAI_API_KEY` to enable live OpenAI/compatible LLM calls. Without an API key, ASPIRE-RAG runs with the built-in **Grounded Mock Synthesizer**.

## Running Tests

```powershell
python -m pytest -v
```
