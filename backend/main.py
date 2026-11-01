
from io import BytesIO
from uuid import uuid4

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from pypdf import PdfReader

from chunking import create_chunk_records
from retrieval import retrieve_relevant_chunks


# --------------------------------------------------
# 1. CREATE FASTAPI APPLICATION
# --------------------------------------------------

app = FastAPI(
    title="ASPIRE-RAG",
    description="Privacy-preserving Agentic RAG system",
    version="1.0.0",
)


# --------------------------------------------------
# 2. ENABLE FRONTEND-BACKEND COMMUNICATION
# --------------------------------------------------

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://127.0.0.1:5500",
        "http://localhost:5500",
        "http://127.0.0.1:5501",
        "http://localhost:5501",
    ],
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)


# --------------------------------------------------
# 3. CONFIGURATION AND TEMPORARY STORAGE
# --------------------------------------------------

MAX_FILE_SIZE = 5 * 1024 * 1024

# Temporary in-memory document storage
documents = {}


# --------------------------------------------------
# 4. REQUEST AND RESPONSE MODELS
# --------------------------------------------------

class ChatRequest(BaseModel):
    question: str


class ChatResponse(BaseModel):
    answer: str
    status: str


class SearchRequest(BaseModel):
    query: str
    top_k: int = 3


# --------------------------------------------------
# 5. HOME ENDPOINT
# --------------------------------------------------

@app.get("/")
def home():
    return {
        "message": "ASPIRE-RAG backend is running",
        "status": "success",
    }


# --------------------------------------------------
# 6. HEALTH CHECK
# --------------------------------------------------

@app.get("/health")
def health():
    return {
        "status": "ok",
        "service": "ASPIRE-RAG API",
    }


# --------------------------------------------------
# 7. AI ASSISTANT CHAT ENDPOINT
# --------------------------------------------------

@app.post("/chat", response_model=ChatResponse)
def chat(request: ChatRequest):

    question = request.question.strip()

    if not question:
        return ChatResponse(
            answer="Please enter a question.",
            status="empty_question",
        )

    # Temporary response until real RAG and AI integration
    answer = (
        "Your question reached the ASPIRE-RAG backend successfully. "
        "The AI retrieval pipeline and privacy-processing agents "
        "will be integrated in the next development stages."
    )

    return ChatResponse(
        answer=answer,
        status="success",
    )


# --------------------------------------------------
# 8. UPLOAD DOCUMENT, EXTRACT TEXT AND GENERATE CHUNKS
# --------------------------------------------------

@app.post("/documents/upload")
async def upload_document(file: UploadFile = File(...)):

    filename = file.filename or "document"

    # Validate extension
    if "." not in filename:
        raise HTTPException(
            status_code=400,
            detail="Only PDF and TXT files are supported.",
        )

    extension = filename.rsplit(".", 1)[-1].lower()

    if extension not in {"pdf", "txt"}:
        raise HTTPException(
            status_code=400,
            detail="Only PDF and TXT files are supported.",
        )

    # Read file and validate size
    content = await file.read(MAX_FILE_SIZE + 1)

    if not content:
        raise HTTPException(
            status_code=400,
            detail="The uploaded file is empty.",
        )

    if len(content) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=413,
            detail="File size must not exceed 5 MB.",
        )

    # Extract document text
    try:

        if extension == "txt":

            try:
                extracted_text = content.decode("utf-8-sig")
            except UnicodeDecodeError:
                extracted_text = content.decode(
                    "utf-8",
                    errors="replace",
                )

        else:

            pdf_reader = PdfReader(BytesIO(content))

            if pdf_reader.is_encrypted:
                raise HTTPException(
                    status_code=400,
                    detail="Password-protected PDFs are not supported.",
                )

            extracted_text = "\n".join(
                page.extract_text() or ""
                for page in pdf_reader.pages
            )

    except HTTPException:
        raise

    except Exception:
        raise HTTPException(
            status_code=400,
            detail="Could not read the uploaded document.",
        )

    extracted_text = extracted_text.strip()

    if not extracted_text:
        raise HTTPException(
            status_code=422,
            detail="No readable text was found in the document.",
        )

    # Generate unique document ID
    document_id = str(uuid4())

    # Generate chunks and metadata
    chunk_records = create_chunk_records(
        text=extracted_text,
        document_id=document_id,
        chunk_size=500,
        overlap=100,
    )

    # Store document and its chunks
    documents[document_id] = {
        "id": document_id,
        "filename": filename,
        "file_type": extension,
        "text": extracted_text,
        "characters": len(extracted_text),
        "chunks": chunk_records,
        "chunk_count": len(chunk_records),
    }

    return {
        "status": "success",
        "message": "Document uploaded, extracted and chunked successfully.",
        "document": {
            "id": document_id,
            "filename": filename,
            "file_type": extension,
            "characters_extracted": len(extracted_text),
            "chunks_generated": len(chunk_records),
            "preview": extracted_text[:500],
        },
    }


# --------------------------------------------------
# 9. LIST ALL UPLOADED DOCUMENTS
# --------------------------------------------------

@app.get("/documents")
def list_documents():

    document_list = []

    for document in documents.values():

        document_list.append({
            "id": document["id"],
            "filename": document["filename"],
            "file_type": document["file_type"],
            "characters": document["characters"],
            "chunk_count": document["chunk_count"],
        })

    return {
        "count": len(document_list),
        "documents": document_list,
    }


# --------------------------------------------------
# 10. VIEW EXTRACTED DOCUMENT TEXT
# --------------------------------------------------

@app.get("/documents/{document_id}/text")
def get_document_text(document_id: str):

    document = documents.get(document_id)

    if document is None:
        raise HTTPException(
            status_code=404,
            detail="Document not found.",
        )

    return {
        "id": document["id"],
        "filename": document["filename"],
        "text": document["text"],
    }


# --------------------------------------------------
# 11. RETRIEVE CHUNKS FOR A DOCUMENT
# --------------------------------------------------

@app.get("/documents/{document_id}/chunks")
def get_document_chunks(document_id: str):

    document = documents.get(document_id)

    if document is None:
        raise HTTPException(
            status_code=404,
            detail="Document not found.",
        )

    return {
        "document_id": document_id,
        "filename": document["filename"],
        "total_chunks": document["chunk_count"],
        "chunks": document["chunks"],
    }


# --------------------------------------------------
# 12. SEARCH RELEVANT DOCUMENT CHUNKS
# --------------------------------------------------

@app.post("/documents/{document_id}/search")
def search_document(
    document_id: str,
    request: SearchRequest
):

    # Validate document ID
    document = documents.get(document_id)

    if document is None:
        raise HTTPException(
            status_code=404,
            detail="Document not found.",
        )

    # Validate query
    if not request.query.strip():
        raise HTTPException(
            status_code=400,
            detail="Search query cannot be empty.",
        )

    # Validate top_k
    if request.top_k < 1 or request.top_k > 10:
        raise HTTPException(
            status_code=400,
            detail="top_k must be between 1 and 10.",
        )

    # Get stored document chunks
    chunks = document.get("chunks", [])

    # Perform keyword-based retrieval
    results = retrieve_relevant_chunks(
        query=request.query,
        chunks=chunks,
        top_k=request.top_k,
    )

    return {
        "status": "success",
        "document_id": document_id,
        "filename": document["filename"],
        "query": request.query,
        "total_results": len(results),
        "results": results,
    }


# --------------------------------------------------
# 13. API INFORMATION
# --------------------------------------------------

@app.get("/api-info")
def api_info():

    return {
        "project": "ASPIRE-RAG",
        "version": "1.0.0",

        "available_endpoints": [
            "/",
            "/health",
            "/chat",
            "/documents/upload",
            "/documents",
            "/documents/{document_id}/text",
            "/documents/{document_id}/chunks",
            "/documents/{document_id}/search",
            "/api-info",
            "/docs",
        ],

        "chat_api_ready": True,
        "document_upload_ready": True,
        "text_extraction_ready": True,
        "text_chunking_ready": True,
        "chunk_metadata_ready": True,
        "document_retrieval_ready": True,
        "retrieval_method": "keyword_matching",
        "real_ai_integration": False,
    }
