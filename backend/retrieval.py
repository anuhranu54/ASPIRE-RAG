
import re


# Common words that should not affect retrieval
STOP_WORDS = {
    "a", "an", "the", "is", "are", "was", "were",
    "what", "which", "who", "whom", "where", "when",
    "why", "how", "does", "do", "did", "can", "could",
    "would", "should", "will", "shall", "has", "have",
    "had", "of", "in", "on", "at", "to", "for", "from",
    "and", "or", "but", "with", "by", "about", "as",
    "it", "this", "that", "these", "those", "i", "you",
    "we", "they", "he", "she", "my", "your", "our",
    "their", "me", "us", "be", "being", "been"
}


def tokenize_text(text: str):
    """
    Convert text into lowercase words and remove common words.
    """
    words = re.findall(r"\b[a-zA-Z0-9]+\b", text.lower())

    return [
        word for word in words
        if word not in STOP_WORDS
    ]


def retrieve_relevant_chunks(
    query: str,
    chunks: list,
    top_k: int = 3
):
    """
    Find relevant document chunks using keyword matching.
    """

    if not query or not query.strip():
        return []

    if not chunks:
        return []

    query_words = set(tokenize_text(query))

    if not query_words:
        return []

    results = []

    for chunk in chunks:
        chunk_text = chunk.get("text", "")

        chunk_words = set(tokenize_text(chunk_text))
        matching_words = query_words.intersection(chunk_words)

        if matching_words:
            score = len(matching_words) / len(query_words)

            results.append({
                "chunk_id": chunk.get("chunk_id"),
                "document_id": chunk.get("document_id"),
                "chunk_index": chunk.get("chunk_index"),
                "text": chunk_text,
                "relevance_score": round(score, 3),
                "matched_keywords": sorted(matching_words)
            })

    results.sort(
        key=lambda item: item["relevance_score"],
        reverse=True
    )

    return results[:top_k]
