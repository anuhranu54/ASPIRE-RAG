
from chunking import split_text_into_chunks

# Sample document text for testing
sample_text = """
ASPIRE-RAG is a privacy-preserving Agentic Retrieval
Augmented Generation system.

It protects confidential enterprise information
while allowing users to ask questions about documents.

The system contains a Query Analysis Agent, Privacy Risk
Agent, Adaptive Secret Splitting, Secure Retrieval,
Controlled AI Generation and Privacy Verification Agent.

The privacy classification levels are Public, Sensitive
and Critical.

The backend is developed using Python and FastAPI.
The frontend uses HTML, CSS and JavaScript.

The system supports PDF and TXT document uploads.
The maximum supported upload size is 5 MB.
""" * 10

# Generate chunks
chunks = split_text_into_chunks(
    sample_text,
    chunk_size=500,
    overlap=100
)

# Display results
print("\n========== CHUNKING TEST ==========")

print("Original text length:", len(sample_text))
print("Total chunks generated:", len(chunks))

for index, chunk in enumerate(chunks, start=1):
    print(f"\n--- CHUNK {index} ---")
    print("Characters:", len(chunk))
    print(chunk)

# Basic validation
assert len(chunks) > 0, "No chunks generated!"

assert all(
    len(chunk) <= 500 for chunk in chunks
), "A chunk exceeds the configured size!"

print("\nChunking test completed successfully!")
