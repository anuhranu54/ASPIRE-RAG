
def build_context(
    retrieved_chunks: list,
    max_context_chars: int = 5000
):
    """
    Combine retrieved document chunks into one context
    string for future AI integration.
    """

    if not retrieved_chunks:
        return ""

    if max_context_chars <= 0:
        raise ValueError(
            "Maximum context size must be greater than zero."
        )

    context_parts = []
    current_length = 0
    separator = "\n"

    for chunk in retrieved_chunks:
        chunk_text = chunk.get("text", "").strip()

        if not chunk_text:
            continue

        chunk_header = (
            f"[Document: {chunk.get('document_id', 'Unknown')}, "
            f"Chunk: {chunk.get('chunk_index', 'Unknown')}]\n"
        )

        chunk_content = chunk_header + chunk_text

        separator_length = len(separator) if context_parts else 0
        remaining_space = (
            max_context_chars - current_length - separator_length
        )

        if remaining_space <= 0:
            break

        chunk_content = chunk_content[:remaining_space]

        context_parts.append(chunk_content)

        current_length += separator_length + len(chunk_content)

        if current_length >= max_context_chars:
            break

    return separator.join(context_parts)
