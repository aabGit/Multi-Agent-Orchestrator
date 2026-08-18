"""Chat answer chain: LLM → RAG → web search → vector store.

General prompts (What is RAG?, Charminar, Hyderabad places) use the LLM only.
Questions about PDFs / uploads / TEST-CODE run the fallback chain.
"""

from __future__ import annotations

from langchain_core.messages import HumanMessage, SystemMessage

from orchestrator.llm import get_chat_model
from orchestrator.rag import recall_pdfs, recall_store
from orchestrator.tools import web_search

LLM_PROMPT = """You answer the user's question from general knowledge.
Be clear and concise. Use short bullets for lists.
Do not mention PDFs, uploads, or RAG unless the user asked about those ideas.
Never tell the user to upload a file.
"""

RAG_PROMPT = """You answer using the PDF notes below.
If the notes do not contain the answer, reply with exactly NOT_FOUND.
"""

WEB_PROMPT = """You answer using the web search snippets below.
Name sources as titles, not invented URLs. If snippets are useless, reply NOT_FOUND.
"""

STORE_PROMPT = """You answer using local vector-store memory below.
If it does not help, say you could not find an answer in the model, PDFs, web, or store.
"""

SUMMARIZE_PROMPT = """Summarize the user's text or document notes in 5-8 short bullets.
No preamble. Keep names, places, and numbers. If the input is already short, tighten it.
"""

PDF_HINTS = (
    "pdf",
    "upload",
    "uploaded",
    "test-code",
    "chunk",
    "this document",
    "the document",
    "sample pdf",
    "from the file",
    "according to the notes",
    "ingested",
)

UNKNOWN_MARKERS = (
    "not_found",
    "i do not know",
    "i don't know",
    "do not know from",
    "don't know from",
    "no pdf",
    "from the uploads",
    "cannot find",
    "no information",
    "not in the notes",
    "no pdf chunks",
)


def wants_document(question: str) -> bool:
    q = question.lower()
    return any(hint in q for hint in PDF_HINTS)


def looks_unknown(text: str) -> bool:
    low = (text or "").strip().lower()
    if not low:
        return True
    return any(marker in low for marker in UNKNOWN_MARKERS)


def _ask(system: str, human: str, temperature: float = 0.2) -> str:
    model = get_chat_model(temperature=temperature)
    response = model.invoke([SystemMessage(content=system), HumanMessage(content=human)])
    return str(response.content).strip()


def answer_question(question: str) -> dict:
    """Return answer, source, used_chunks, path."""
    path: list[str] = []
    if not wants_document(question):
        answer = _ask(LLM_PROMPT, question)
        return {
            "answer": answer,
            "source": "llm",
            "used_chunks": 0,
            "path": ["llm"],
            "function": "chat → LLM",
        }

    path.append("llm")
    first = _ask(LLM_PROMPT, question)
    if not looks_unknown(first):
        return {
            "answer": first,
            "source": "llm",
            "used_chunks": 0,
            "path": path,
            "function": "chat → LLM (pdf-kind, model knew)",
        }

    notes = recall_pdfs(question)
    path.append("rag")
    if notes:
        packed = "\n\n".join(notes[:8])
        rag_answer = _ask(RAG_PROMPT, f"Question:\n{question}\n\nPDF notes:\n{packed}")
        if not looks_unknown(rag_answer):
            return {
                "answer": rag_answer,
                "source": "rag",
                "used_chunks": len(notes),
                "path": path,
                "function": "chat → LLM unknown → recall_pdfs",
            }

    path.append("web")
    hits: list[dict] = []
    try:
        hits = web_search(question, max_results=5)
    except Exception as exc:  # noqa: BLE001
        path.append(f"web_error:{type(exc).__name__}")
    if hits:
        snippets = "\n".join(
            f"- {row.get('title')}: {row.get('snippet')} ({row.get('url')})" for row in hits
        )
        web_answer = _ask(WEB_PROMPT, f"Question:\n{question}\n\nSnippets:\n{snippets}")
        if not looks_unknown(web_answer):
            return {
                "answer": web_answer,
                "source": "web",
                "used_chunks": 0,
                "path": path,
                "function": "chat → LLM → RAG miss → web_search",
            }

    path.append("store")
    stored = recall_store(question, k=4)
    if stored.strip():
        store_answer = _ask(STORE_PROMPT, f"Question:\n{question}\n\nStore:\n{stored}")
        return {
            "answer": store_answer,
            "source": "store",
            "used_chunks": 0,
            "path": path,
            "function": "chat → LLM → RAG → web miss → chroma/pinecone",
        }

    return {
        "answer": "I could not find this in the model, uploaded PDFs, web search, or the local vector store.",
        "source": "none",
        "used_chunks": 0,
        "path": path,
        "function": "chat fallback exhausted",
    }


def summarize_text(text: str) -> dict:
    body = (text or "").strip()
    if not body:
        return {"summary": "Nothing to summarize.", "source": "none", "optimized": True}
    if len(body) < 160:
        return {"summary": body, "source": "passthrough", "optimized": True}
    summary = _ask(SUMMARIZE_PROMPT, body[:8000], temperature=0.1)
    return {"summary": summary, "source": "llm", "optimized": False}
