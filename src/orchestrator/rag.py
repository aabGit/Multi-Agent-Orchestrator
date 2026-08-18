from __future__ import annotations

from chromadb import PersistentClient

from orchestrator.config import get_settings
from orchestrator.pinecone_store import (
    TEXT_FIELD,
    namespace_for,
    record_id,
    search_text,
    upsert_records,
    uses_pinecone,
)


def remember(task: str, kind: str, text: str) -> None:
    body = text[:8000]
    if uses_pinecone():
        upsert_records(
            namespace_for(task),
            [
                {
                    "_id": record_id(task, kind),
                    TEXT_FIELD: body,
                    "task": task[:500],
                    "kind": kind,
                }
            ],
        )
        return
    settings = get_settings()
    client = PersistentClient(path=settings.chroma_path)
    collection = client.get_or_create_collection(name=settings.chroma_collection)
    collection.upsert(
        ids=[f"{task[:40]}-{kind}"],
        documents=[body],
        metadatas=[{"task": task[:200], "kind": kind}],
    )


PDF_NAMESPACE = "pdf-uploads"


def ingest_pdf_chunks(filename: str, chunks: list[str], parts: list[str] | None = None) -> int:
    """Store PDF chunks. kind stays 'pdf' so recall still finds them. part is text|table|image."""
    if uses_pinecone():
        records = []
        for index, chunk in enumerate(chunks):
            part = (parts[index] if parts and index < len(parts) else "text")[:20]
            records.append(
                {
                    "_id": record_id(filename, str(index)),
                    TEXT_FIELD: chunk,
                    "filename": filename[:200],
                    "kind": "pdf",
                    "part": part,
                }
            )
        upsert_records(PDF_NAMESPACE, records)
        return len(records)
    settings = get_settings()
    client = PersistentClient(path=settings.chroma_path)
    collection = client.get_or_create_collection(name=settings.chroma_pdf_collection)
    ids = []
    documents = []
    metadatas = []
    safe = str(abs(hash(filename)))
    for index, chunk in enumerate(chunks):
        part = (parts[index] if parts and index < len(parts) else "text")[:20]
        ids.append(f"pdf-{safe}-{index}")
        documents.append(chunk)
        metadatas.append({"filename": filename, "kind": "pdf", "part": part})
    if documents:
        collection.upsert(ids=ids, documents=documents, metadatas=metadatas)
    return len(documents)


def recall_pdfs(question: str, k: int = 6) -> list[str]:
    """Retrieve PDF chunks for the chat endpoint."""
    if uses_pinecone():
        return search_text(
            namespace=PDF_NAMESPACE,
            query=question,
            k=k,
            fields=[TEXT_FIELD, "filename"],
            filter={"kind": {"$eq": "pdf"}},
        )
    settings = get_settings()
    client = PersistentClient(path=settings.chroma_path)
    collection = client.get_or_create_collection(name=settings.chroma_pdf_collection)
    if collection.count() == 0:
        return []
    result = collection.query(
        query_texts=[question],
        n_results=min(k, collection.count()),
    )
    return (result.get("documents") or [[]])[0]


def recall_store(question: str, k: int = 4) -> str:
    """Last-resort query against the agent memory collection (not PDFs)."""
    try:
        if uses_pinecone():
            return "\n\n".join(
                search_text(
                    namespace="orchestrator-store",
                    query=question,
                    k=k,
                    fields=[TEXT_FIELD, "kind"],
                )
            )
        settings = get_settings()
        client = PersistentClient(path=settings.chroma_path)
        collection = client.get_or_create_collection(name=settings.chroma_collection)
        if collection.count() == 0:
            return ""
        result = collection.query(query_texts=[question], n_results=min(k, collection.count()))
        docs = (result.get("documents") or [[]])[0]
        return "\n\n".join(docs)
    except Exception:  # noqa: BLE001
        return ""


def recall(task: str, k: int = 4) -> str:
    if uses_pinecone():
        docs = search_text(
            namespace=namespace_for(task),
            query=task,
            k=k,
            fields=[TEXT_FIELD, "kind"],
            filter={"task": {"$eq": task[:500]}},
        )
        return "\n\n".join(docs)
    settings = get_settings()
    client = PersistentClient(path=settings.chroma_path)
    collection = client.get_or_create_collection(name=settings.chroma_collection)
    if collection.count() == 0:
        return ""
    result = collection.query(query_texts=[task], n_results=min(k, collection.count()))
    docs = (result.get("documents") or [[]])[0]
    return "\n\n".join(docs)
