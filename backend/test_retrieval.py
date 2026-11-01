
from retrieval import retrieve_relevant_chunks


# Sample document chunks for testing
sample_chunks = [
    {
        "chunk_id": "chunk-1",
        "document_id": "doc-1",
        "chunk_index": 0,
        "text": "ASPIRE-RAG uses Python and FastAPI for its backend development."
    },
    {
        "chunk_id": "chunk-2",
        "document_id": "doc-1",
        "chunk_index": 1,
        "text": "The frontend uses HTML, CSS, and JavaScript."
    },
    {
        "chunk_id": "chunk-3",
        "document_id": "doc-1",
        "chunk_index": 2,
        "text": "The project uses PDF and TXT files for document uploads."
    },
    {
        "chunk_id": "chunk-4",
        "document_id": "doc-1",
        "chunk_index": 3,
        "text": "The Privacy Risk Agent classifies information as PUBLIC, SENSITIVE, or CRITICAL."
    }
]


# Test 1: Search for backend framework
print("\nTEST 1: Backend framework retrieval")

results = retrieve_relevant_chunks(
    query="Which backend framework does ASPIRE-RAG use?",
    chunks=sample_chunks,
    top_k=3
)

for result in results:
    print("\nChunk ID:", result["chunk_id"])
    print("Relevance Score:", result["relevance_score"])
    print("Matched Keywords:", result["matched_keywords"])
    print("Text:", result["text"])

assert len(results) > 0
assert results[0]["chunk_id"] == "chunk-1"


# Test 2: Search for frontend technologies
print("\nTEST 2: Frontend technology retrieval")

results = retrieve_relevant_chunks(
    query="Which frontend technologies are used?",
    chunks=sample_chunks,
    top_k=3
)

assert len(results) > 0
assert results[0]["chunk_id"] == "chunk-2"


# Test 3: Empty query
print("\nTEST 3: Empty query handling")

results = retrieve_relevant_chunks(
    query="",
    chunks=sample_chunks
)

assert results == []


# Test 4: No matching keywords
print("\nTEST 4: No matching results")

results = retrieve_relevant_chunks(
    query="What is the weather today?",
    chunks=sample_chunks
)

assert results == []


print("\nAll retrieval tests passed successfully!")
