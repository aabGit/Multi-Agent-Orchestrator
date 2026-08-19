# Multi-Agent Orchestrator

## Overview

This repository is an independent hands-on AI architecture project that demonstrates multi-agent orchestration, retrieval-augmented generation, FastAPI services, JWT-based authentication, MCP-style tool usage, and distributed-application patterns without claiming a production deployment.

The implementation centers on a LangGraph supervisor that routes work to a researcher, writer, coder, and reviewer. The system also includes optional PDF ingestion, local Chroma fallback, Pinecone integration when configured, and multiple FastAPI processes that can run in the same codebase as separate local services.

## Architecture

This project is not a cloud-native platform or Kubernetes deployment. It is a single Python repository with multiple independently runnable FastAPI processes for local development and demonstration.

```mermaid
flowchart TD
    A[HTTP client or UI] --> B[FastAPI API :8002]
    B --> C[LangGraph supervisor]
    C --> D[Researcher]
    C --> E[Writer]
    C --> F[Coder]
    C --> G[Reviewer]
    B --> H[RAG retrieval / PDF ingestion]
    H --> I[Chroma or Pinecone]
    B --> J[MCP tool layer]
    B --> K[Auth service :8003]
    B --> L[PDF service :8005]
    B --> M[Optional gateway :8004]
```

The repo does not include a React frontend in this workspace. The project behaves as a backend service and local demo architecture.

## Services

| Service                    | Purpose                                            | Port     | Run command                          |
| -------------------------- | -------------------------------------------------- | -------- | ------------------------------------ |
| orchestrator.api           | Main RAG/chat API and LangGraph execution endpoint | 8002     | python -m orchestrator.api           |
| orchestrator.auth_service  | JWT login, refresh rotation, auth endpoints        | 8003     | python -m orchestrator.auth_service  |
| orchestrator.pdf_service   | PDF store and Google Drive integration             | 8005     | python -m orchestrator.pdf_service   |
| orchestrator.gateway       | Optional proxy/gateway process                     | 8004     | python -m orchestrator.gateway       |
| orchestrator.microservices | Starts the local service set together              | multiple | python -m orchestrator.microservices |

These are separate local FastAPI processes in one repository, not a production service mesh or Kubernetes deployment.

## AI Workflow

The runtime workflow is implemented in the LangGraph graph in [src/orchestrator/graph.py](src/orchestrator/graph.py) and worker logic in [src/orchestrator/agents.py](src/orchestrator/agents.py).

- Supervisor: decides the next worker based on task state and turn count.
- Researcher: gathers external search results and summarizes them.
- Writer: produces a markdown-style deliverable from notes and prior review feedback.
- Coder: generates Python code when the task requires implementation.
- Reviewer: evaluates quality and returns approval or issues.
- State: shared typed state stores task, notes, draft, code, review, log, and turn count.
- Routing: conditional edges route from supervisor to researcher, writer, coder, reviewer, or finish.
- Finish condition: graph exits when the supervisor chooses finish or the turn limit is reached.

The state machine is intentionally simple and transparent rather than a large autonomous system.

## RAG

The retrieval pipeline is implemented in [src/orchestrator/rag.py](src/orchestrator/rag.py), [src/orchestrator/pdf_ingest.py](src/orchestrator/pdf_ingest.py), and [src/orchestrator/pinecone_store.py](src/orchestrator/pinecone_store.py).

- Document ingestion: uploaded PDF files are parsed with pypdf, chunked, and indexed.
- Chunking: text is split into word-based windows with overlap; tables are stored as markdown; images are kept as metadata pointers.
- Embeddings: the project uses Pinecone vector search when PINECONE_API_KEY is present; otherwise it falls back to local Chroma.
- Vector store: Chroma via PersistentClient or Pinecone index.
- Retrieval: recall functions query vector memory for task memory or PDF chunks.
- Context construction: retrieved text is joined into memory blocks and passed into the model prompt.
- Answer generation: the FastAPI chat flow calls the LLM and includes retrieved context for answer synthesis.

The default behavior is local Chroma unless Pinecone is configured with a valid API key.

## Authentication

Authentication is implemented in [src/orchestrator/auth.py](src/orchestrator/auth.py) and exposed through the FastAPI services.

- JWT access tokens: used for authorization on protected endpoints.
- Refresh tokens: issued alongside access tokens for token renewal.
- Refresh-token rotation: the refresh flow validates a JWT, consumes the stored JTI, and issues a new pair.
- RBAC/role claims: role is stored in the JWT as admin or user.
- Authentication service: [src/orchestrator/auth_service.py](src/orchestrator/auth_service.py) handles login and token exchange.
- Environment-based credentials: demo users are loaded from environment variables such as AUTH_USERNAME, AUTH_PASSWORD, and GUEST_PASSWORD.

No real credentials are committed to the repository. Use placeholders in the environment files.

## MCP and Tools

The MCP integration exists in [src/orchestrator/mcp_server.py](src/orchestrator/mcp_server.py), and tool execution is in [src/orchestrator/tools.py](src/orchestrator/tools.py).

- search_web: performs web search using DuckDuckGo.
- fetch_page: fetches and cleans a page body for downstream reasoning.
- MCP server: exposes these tools as an MCP endpoint for local demo usage.

This is a lightweight local tool layer, not a full distributed tool platform.

## Configuration

The repository expects environment variables to be supplied via a local .env file copied from [.env.example](.env.example).

Important variables include:

- LLM_PROVIDER
- OPENAI_API_KEY, ANTHROPIC_API_KEY, OLLAMA_HOST, etc.
- VECTOR_DB, PINECONE_API_KEY, CHROMA_PATH
- JWT_SECRET, AUTH_USERNAME, AUTH_PASSWORD, GUEST_USERNAME, GUEST_PASSWORD
- KAFKA_ENABLED, REDIS_ENABLED, NEO4J_ENABLED
- GOOGLE_DRIVE_FOLDER_ID and GOOGLE_DRIVE_CREDENTIALS_FILE when using Drive-backed PDF features

The project is designed to run with placeholders and optional external credentials. No real secrets should be saved in the repository.

## Running Locally

First, install dependencies and create the local environment:

```bash
cd /Users/aleembasha/Projects/multi-agent-orchestrator
python3.11 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env
```

Then start the main API:

```bash
python -m orchestrator.api
```

The app listens on port 8002 by default and exposes health and docs endpoints.

Start the auth service:

```bash
python -m orchestrator.auth_service
```

This listens on port 8003 by default.

Start multiple local services together:

```bash
python -m orchestrator.microservices
```

This launches the API, auth service, and PDF service on their configured ports.

The optional gateway process is enabled only when GATEWAY_ENABLED=true:

```bash
python -m orchestrator.gateway
```

The CLI entry point is available as:

```bash
python -m orchestrator.cli "Explain the supervisor pattern in one paragraph"
```

This requires a configured LLM provider and credentials in the environment.

## Project Structure

- [src/orchestrator/api.py](src/orchestrator/api.py): FastAPI main application and routes.
- [src/orchestrator/agents.py](src/orchestrator/agents.py): supervisor and worker behavior.
- [src/orchestrator/graph.py](src/orchestrator/graph.py): LangGraph workflow definition.
- [src/orchestrator/graph_store.py](src/orchestrator/graph_store.py): optional Neo4j / in-memory supervisor hops.
- [src/orchestrator/rag.py](src/orchestrator/rag.py): retrieval and memory logic.
- [src/orchestrator/pdf_ingest.py](src/orchestrator/pdf_ingest.py): PDF text and table extraction.
- [src/orchestrator/auth.py](src/orchestrator/auth.py): JWT and refresh-token logic.
- [src/orchestrator/auth_service.py](src/orchestrator/auth_service.py): auth microservice.
- [src/orchestrator/pdf_service.py](src/orchestrator/pdf_service.py): PDF microservice.
- [src/orchestrator/gateway.py](src/orchestrator/gateway.py): optional proxy process.
- [src/orchestrator/mcp_server.py](src/orchestrator/mcp_server.py): MCP tool server.
- [src/orchestrator/config.py](src/orchestrator/config.py): settings and environment-backed configuration.
- [tests/test_core.py](tests/test_core.py): core behavior tests.
- [tests/test_microservices.py](tests/test_microservices.py): service-level tests.

## Architecture Trade-offs

### Why microservices-style architecture?

Because the repository demonstrates separate local processes for auth, API, and PDF handling without requiring a full deployment platform. This makes boundaries visible and easy to reason about in an interview or learning environment.

### Why not a monolith?

The project keeps the main services independent to show how separate concerns can be split across processes while still living in one codebase.

### Why separate processes?

It clarifies service boundaries, local port separation, and the idea that authentication, PDF ingest, and API logic can evolve independently.

### What are the trade-offs?

More startup complexity, multiple ports, and more moving parts than a single app. The architecture is educational and local-first, not a production operating model.

### What would change for production?

A production version would likely add stricter deployment, service discovery, secrets management, observability, and network controls. This repo intentionally stops short of claiming those capabilities.

## Limitations

This project is intentionally limited and honest about its scope:

- It is a local development and interview project, not a production deployment.
- There is no Kubernetes, service mesh, or cloud orchestration configuration in this repository.
- LLM access requires external credentials or a local provider such as Ollama.
- Pinecone is optional and only used if configured.
- Google Drive integration requires valid credentials and a configured folder.
- Kafka and Redis are optional and disabled by default.
- The gateway is optional and not required for the main workflow.

## Interview Discussion

### Why LangGraph?

It gives a clear state machine and explicit routing between worker nodes, which makes the agent orchestration easy to explain and debug.

### Why multi-agent architecture?

It separates research, writing, coding, and review into distinct responsibilities while keeping one coordinator in charge.

### Why RAG?

The system adds retrieval to improve factual grounding and context for user questions and PDF content.

### Why microservices?

The repo demonstrates how different responsibilities can be isolated into separate local FastAPI processes without requiring a production platform.

### Why separate FastAPI processes?

It keeps concerns like auth, PDF handling, and API logic visibly separated and highlights the trade-offs of local service boundaries.

### Why JWT refresh tokens?

They support short-lived access tokens and stateful rotation for safer login flows without hard-coding credentials.

### How are failures handled?

Kafka publishes are optional and fail-safe, Redis refresh tokens degrade to in-memory storage when disabled, and the app returns controlled HTTP errors rather than crashing the whole service.

### How would this change for production?

The same architecture would likely mature into controlled deployment, proper secret storage, more observability, and stronger authentication and scaling policies.

## Security

This project follows a simple rule: secrets are loaded from environment variables, not committed to code.

- .env is ignored by Git.
- .env.example contains placeholders only.
- JWT secret values and provider keys must be configured outside source control.

Do not commit real secrets or local credentials.
