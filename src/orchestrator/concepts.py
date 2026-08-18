"""Sidebar concept cards. React loads these from GET /concepts."""

from __future__ import annotations


def list_concepts() -> list[dict]:
    return [
        {
            "id": "rag",
            "title": "What is RAG?",
            "text": "Retrieval Augmented Generation: split docs into chunks, store embeddings, retrieve the nearest chunks, then the LLM writes from those notes. In this app: upload PDF → ingest_pdf_chunks → chat → recall_pdfs.",
        },
        {
            "id": "react",
            "title": "What is React?",
            "text": "A UI library. The screen is a tree of components. This host app on :5173/:5175 owns login, chat, and the loader.",
        },
        {
            "id": "angular",
            "title": "What is Angular?",
            "text": "A full framework (modules, DI, TypeScript-first). We did not use it here. React is the common choice for a chat shell like this.",
        },
        {
            "id": "microservice",
            "title": "What is a microservice?",
            "text": "A small program with one job and its own process. Here: research 8001, RAG/orchestrator 8002, auth 8003. They talk over HTTP JSON, not one giant file.",
        },
        {
            "id": "mfe",
            "title": "What is a micro-frontend?",
            "text": "Split the UI into independently built pieces. The left sidebar is mfe-sidebar on :5174. The host lazy-loads it and falls back to local Sidebar.tsx.",
        },
        {
            "id": "kafka",
            "title": "What is Kafka?",
            "text": "A log of events many services can read. We publish pdf.uploaded and chat.asked when KAFKA_ENABLED=true. If Kafka is down, chat still works.",
        },
        {
            "id": "redis",
            "title": "What is Redis?",
            "text": "An in-memory store. We use it (when REDIS_ENABLED=true) to hold refresh-token ids so rotation survives a process restart. If Redis is off, tokens live in a Python dict.",
        },
    ]
