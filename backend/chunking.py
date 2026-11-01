
def split_text_into_chunks(
    text: str,
    chunk_size: int = 500,
    overlap: int = 100
):
    """
    Divide document text into smaller overlapping chunks.

    Args:
        text: Extracted document text.
        chunk_size: Maximum number of characters per chunk.
        overlap: Number of characters shared between chunks.

    Returns:
        List of text chunks.
    """

    if not text or not text.strip():
        return []

    if chunk_size <= 0:
        raise ValueError("Chunk size must be greater than zero.")

    if overlap < 0 or overlap >= chunk_size:
        raise ValueError(
            "Overlap must be non-negative and smaller than chunk size."
        )

    text = text.strip()
    chunks = []

    start = 0
    text_length = len(text)

    while start < text_length:
        end = min(start + chunk_size, text_length)

        # Prefer ending at a word boundary.
        if end < text_length:
            boundary = text.rfind(" ", start, end)

            if boundary > start:
                end = boundary

        chunk = text[start:end].strip()

        if chunk:
            chunks.append(chunk)

        if end >= text_length:
            break

        start = end - overlap

    return chunks

import uuid


def create_chunk_records(
    text: str,
    document_id: str,
    chunk_size: int = 500,
    overlap: int = 100
):
    """
    Create chunks with unique IDs and document metadata.
    """

    chunks = split_text_into_chunks(
        text,
        chunk_size=chunk_size,
        overlap=overlap
    )

    total_chunks = len(chunks)
    chunk_records = []

    for index, chunk_text in enumerate(chunks):

        record = {
            "chunk_id": str(uuid.uuid4()),
            "document_id": document_id,
            "chunk_index": index,
            "total_chunks": total_chunks,
            "text": chunk_text,
            "character_count": len(chunk_text)
        }

        chunk_records.append(record)

    return chunk_records
