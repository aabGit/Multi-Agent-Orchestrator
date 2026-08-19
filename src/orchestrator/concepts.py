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
            "text": "A small program with one job and its own process. Project 2 Python services: RAG 8002, auth 8003, PDF/Drive store 8005, optional gateway 8004. Research agent is 8001 in the other repo. They talk over HTTP JSON and share a JWT secret.",
        },
        {
            "id": "mfe",
            "title": "What is a micro-frontend?",
            "text": "Split the UI into independently built apps. Host shell (login + chat) is rag-application-frontend on :5173. Sidebar is the remote MFE on :5174 (mfe-sidebar). The host lazy-loads sidebar/Sidebar and falls back to the local Sidebar if the remote is down.",
        },
        {
            "id": "kafka",
            "title": "What is Kafka?",
            "text": "A log of events many services can read. We publish pdf.uploaded and chat.asked when KAFKA_ENABLED=true. If Kafka is down, chat still works.",
        },
        {
            "id": "neo4j",
            "title": "What is Neo4j?",
            "text": "A graph database (nodes + named relationships + properties), queried with Cypher. Why: path questions like who assigned whom — not similar PDF text (that is Chroma). Syntax: MERGE (s:Agent {name:$src})-[:ASSIGNED]->(d). Realtime: supervisor_node writes the hop in the same /run request. Default NEO4J_ENABLED=false; hops still sit in memory.",
        },
        {
            "id": "redis",
            "title": "What is Redis?",
            "text": "An in-memory store. We use it (when REDIS_ENABLED=true) to hold refresh-token ids so rotation survives a process restart. If Redis is off, tokens live in a Python dict.",
        },
    ]
