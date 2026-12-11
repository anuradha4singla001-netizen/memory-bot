"""
query/rag_engine.py
-------------------
The brain — finds relevant history then asks Ollama to answer.

What changed vs Gemini version:
- Instead of calling Google's API, we call Ollama running locally
- Ollama runs the LLM on YOUR machine — private, free, no internet needed
- Works with any model you have pulled: llama3, mistral, deepseek, etc.

RAG = Retrieval Augmented Generation
1. RETRIEVE: find most relevant chunks from ChromaDB
2. AUGMENT:  add them to the prompt as context
3. GENERATE: Ollama reads the evidence and answers the question
"""

import json
import re
import urllib.request


# ── Ollama LLM caller ────────────────────────────────────────────────────────

def call_ollama(prompt: str, model: str = "llama3", system: str = "") -> str:
    """
    Calls Ollama's local API and returns the response text.

    Ollama's /api/generate endpoint:
    - "model":  which model to use (must be pulled first with ollama pull)
    - "prompt": the question/input
    - "system": sets the AI's persona/instructions
    - "stream": false = wait for full response (simpler than streaming)

    Args:
        prompt: the user's question with context
        model:  ollama model name e.g. "llama3", "mistral", "deepseek-r1"
        system: system instruction (sets AI's role)
    """
    body = json.dumps({
        "model":  model,
        "prompt": prompt,
        "system": system,
        "stream": False,
        "options": {
            "temperature": 0.1,    # low = more factual answers
            "num_predict": 1000,   # max tokens in response
        }
    }).encode("utf-8")

    req = urllib.request.Request(
        "http://localhost:11434/api/generate",
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST"
    )

    try:
        with urllib.request.urlopen(req, timeout=120) as response:
            result = json.loads(response.read())
            return result.get("response", "No response from model.")
    except Exception as e:
        raise RuntimeError(
            f"Ollama call failed. Is Ollama running? Try: ollama serve\n"
            f"Also make sure the model is pulled: ollama pull llama3\n"
            f"Error: {e}"
        )


# ── Main Q&A function ────────────────────────────────────────────────────────

def ask_memory(question: str, vector_store, model: str = "llama3") -> str:
    """
    Full RAG pipeline using local Ollama.

    1. Search ChromaDB for the 8 most relevant history chunks
    2. Format them as context
    3. Ask Ollama to answer using only that real evidence
    """

    # Step 1 — retrieve relevant chunks
    results = vector_store.search(question, n_results=8)

    if not results:
        return "No relevant history found. Try ingesting some data first."

    # Step 2 — format context
    context_parts = []
    for r in results:
        m = r["metadata"]
        header = f"[{m.get('type','doc').upper()} | {m.get('author','?')} | {m.get('date','?')}]"
        context_parts.append(f"{header}\n{r['content']}")

    context = "\n\n---\n\n".join(context_parts)

    # Step 3 — system instruction
    system = """You are an institutional memory engine for a software codebase.
Answer questions about WHY decisions were made, WHO knows what, and WHAT happened historically.
Use ONLY the provided context — do not invent information.
Cite commit messages, PR titles, Jira tickets, and author names when relevant.
If the context lacks enough info, say so clearly."""

    # Step 4 — build prompt
    prompt = f"""Here is relevant history from the codebase:

{context}

---

Question: {question}

Answer based only on the context above:"""

    return call_ollama(prompt, model=model, system=system)


# ── Slack-friendly version ───────────────────────────────────────────────────

def ask_memory_slack(question: str, vector_store, model: str = "llama3") -> str:
    """Same as ask_memory but converts markdown to Slack format."""
    answer = ask_memory(question, vector_store, model=model)
    answer = re.sub(r'\*\*(.+?)\*\*', r'*\1*', answer)   # **bold** → *bold*
    answer = re.sub(r'#{1,3}\s+(.+)', r'*\1*', answer)    # ### Heading → *Heading*
    return answer


# ── List available Ollama models ─────────────────────────────────────────────

def get_available_models() -> list[str]:
    """Returns list of models you have pulled in Ollama."""
    try:
        req = urllib.request.Request("http://localhost:11434/api/tags", method="GET")
        with urllib.request.urlopen(req, timeout=5) as response:
            result = json.loads(response.read())
            return [m["name"] for m in result.get("models", [])]
    except Exception:
        return ["llama3"]  # fallback default
