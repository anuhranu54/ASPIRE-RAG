
from context_builder import build_context

sample_chunks = [
    {
        "document_id": "doc-1",
        "chunk_index": 0,
        "text": "ASPIRE-RAG uses Python and FastAPI for its backend."
    },
    {
        "document_id": "doc-1",
        "chunk_index": 1,
        "text": "The frontend uses HTML, CSS, and JavaScript."
    }
]

# TEST 1: Build context from retrieved chunks
print("TEST 1: Context generation")

context = build_context(sample_chunks)

print(context)

assert "Python and FastAPI" in context
assert "HTML, CSS, and JavaScript" in context

# TEST 2: Empty chunks
print("\nTEST 2: Empty input")

assert build_context([]) == ""

# TEST 3: Context size limit
print("\nTEST 3: Context size limit")

limited_context = build_context(
    sample_chunks,
    max_context_chars=100
)

assert len(limited_context) <= 100

# TEST 4: Invalid context size
print("\nTEST 4: Invalid context size")

try:
    build_context(sample_chunks, max_context_chars=0)
    assert False, "Expected ValueError"
except ValueError:
    print("Invalid context size handled correctly.")

print("\nAll context builder tests passed successfully!")
