"""
processing/chunker.py
---------------------
Splits large documents into smaller overlapping pieces.

Why?
- Ollama's context window has limits
- Smaller chunks give more precise search results
- Overlap (50 words) prevents important sentences being cut in half
"""


def chunk_documents(documents: list[dict], chunk_size: int = 400, overlap: int = 50) -> list[dict]:
    """
    Splits documents into overlapping word chunks.

    Args:
        documents:  list of dicts from github/jira ingesters
        chunk_size: target words per chunk
        overlap:    words repeated between adjacent chunks
    """
    chunks = []

    for doc in documents:
        content = doc.get("content", "").strip()
        if not content:
            continue

        words = content.split()

        if len(words) <= chunk_size:
            chunks.append({**doc, "chunk": content})
        else:
            step = chunk_size - overlap
            for i in range(0, len(words), step):
                chunk_text = " ".join(words[i:i + chunk_size])
                chunks.append({
                    **doc,
                    "chunk": chunk_text,
                    "chunk_index": i // step
                })
                if i + chunk_size >= len(words):
                    break

    print(f"Chunking: {len(documents)} docs → {len(chunks)} chunks")
    return chunks
