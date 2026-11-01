
from chunking import create_chunk_records

# Sample document
sample_text = """
ASPIRE-RAG is a privacy-preserving Agentic RAG system.

It uses a Query Analysis Agent and Privacy Risk Agent.

The system classifies information as Public, Sensitive,
and Critical.

It uses adaptive secret splitting and secure retrieval.

The backend uses Python and FastAPI.
The frontend uses HTML, CSS and JavaScript.
""" * 10

# Example document ID
document_id = "DOC-001"

# Generate chunk records
records = create_chunk_records(
    text=sample_text,
    document_id=document_id,
    chunk_size=500,
    overlap=100
)

print("\n========== CHUNK METADATA TEST ==========")

print("Document ID:", document_id)
print("Total chunks:", len(records))

for record in records:
    print("\n------------------------------")
    print("Chunk ID:", record["chunk_id"])
    print("Document ID:", record["document_id"])
    print("Chunk Index:", record["chunk_index"])
    print("Total Chunks:", record["total_chunks"])
    print("Character Count:", record["character_count"])
    print("Chunk Text:")
    print(record["text"])

# Validation
assert len(records) > 0
assert all(record["document_id"] == document_id for record in records)
assert all(record["chunk_id"] for record in records)
assert len(set(record["chunk_id"] for record in records)) == len(records)
assert all(record["chunk_index"] == i for i, record in enumerate(records))

print("\nAll metadata tests passed successfully!")
