# Multi-Agent Orchestrator

A LangGraph supervisor that coordinates four specialist agents (researcher, writer, coder, reviewer), plus a retrieval-augmented chat service over uploaded PDFs, behind a JWT-secured FastAPI backend.

> **Status:** independent hands-on project, built to explore agent orchestration and RAG design end to end. It runs locally; it is not a production deployment. See [Status and roadmap](#status-and-roadmap).

---

## Problem it solves

Single-prompt LLM calls are hard to control on multi-step work: research, drafting, coding and quality review all get mixed into one answer, and when it goes wrong you cannot see where.

This project splits that work into specialist agents with **one supervisor in charge**, so every hand-off is explicit, logged and bounded. Next to it, a **document Q&A path** answers questions about uploaded PDFs and falls back in a fixed order (model → PDF retrieval → web search → memory store) so you always know which source produced the answer.

---

## Architecture

There are two main flows in the API:

- **`POST /run`**: the multi-agent workflow (LangGraph).
- **`POST /chat`**: the RAG question-answering chain over uploaded PDFs.

```mermaid
flowchart TB
    Client[Client / UI] -->|JWT| API[FastAPI API :8002<br/>rate limit · input/output guardrails]
    Auth[Auth service :8003<br/>JWT access + refresh rotation] -.issues tokens.-> Client

    subgraph Agents["POST /run · LangGraph supervisor pattern"]
        direction TB
        SUP{{Supervisor<br/>LLM picks next worker<br/>JSON output · MAX_TURNS brake}}
        R[Researcher<br/>web search + page fetch]
        W[Writer<br/>markdown deliverable]
        C[Coder<br/>Python module]
        V[Reviewer<br/>issues / approve]
        F([Finish])
        SUP --> R & W & C & V
        R & W & C & V -->|update shared state| SUP
        SUP --> F
    end

    subgraph RAG["POST /upload + POST /chat · RAG pipeline"]
        direction TB
        UP[PDF upload<br/>pypdf / pdfplumber] --> CH[Chunking<br/>400-word windows, 60 overlap<br/>tables as markdown<br/>images as metadata pointers]
        CH --> VS[(Vector store<br/>Pinecone integrated embeddings<br/>or local Chroma)]
        Q[Question] --> L1[1 · LLM only]
        L1 -->|document question, model unsure| L2[2 · Retrieve PDF chunks]
        L2 -->|NOT_FOUND| L3[3 · Web search]
        L3 -->|NOT_FOUND| L4[4 · Agent memory store]
        VS --> L2
    end

    API --> Agents
    API --> RAG
    Agents -->|remember / recall team memory| VS
    R --> Tools[Tools: DuckDuckGo search, page fetch<br/>also exposed as an MCP server]
    Agents -.supervisor hops.-> NEO[(Neo4j, optional)]
    API -.events.-> KAFKA[(Kafka, optional)]
    Auth -.refresh token ids.-> REDIS[(Redis, optional)]
    API --> LLM[LLM factory<br/>OpenAI · Anthropic · Ollama · Azure OpenAI · Bedrock]
```

### Multi-agent workflow (`/run`)

Code: [`graph.py`](src/orchestrator/graph.py), [`agents.py`](src/orchestrator/agents.py), [`state.py`](src/orchestrator/state.py)

| Node | What it does |
| --- | --- |
| **Supervisor** | Sends a trimmed snapshot of shared state to the LLM and asks for JSON `{"next": ..., "reason": ...}`. Invalid output falls back to a safe default. Stops at `MAX_TURNS` (default 8). |
| **Researcher** | Runs a web search, fetches the top 3 pages, stores raw notes in vector memory, then summarises them into bullets with URLs. |
| **Writer** | Writes a markdown deliverable from the notes (or recalled memory) and addresses any reviewer comments. |
| **Coder** | Produces a single runnable Python module, only when the task asks for code. |
| **Reviewer** | Lists issues and says whether the work is good enough. The supervisor reads this and decides whether to send it back to the writer. |
| **Finish** | Packages the final output. |

Agents never call each other. They write to one typed shared state (`notes`, `draft`, `code`, `review`, `log`, `turn`) and return control to the supervisor. Every routing decision is appended to `log` and, optionally, recorded as a graph edge in Neo4j, so a run can be replayed and explained.

### RAG pipeline (`/upload`, `/chat`)

Code: [`pdf_ingest.py`](src/orchestrator/pdf_ingest.py), [`rag.py`](src/orchestrator/rag.py), [`pinecone_store.py`](src/orchestrator/pinecone_store.py), [`chat_pipeline.py`](src/orchestrator/chat_pipeline.py)

- **Ingestion:** PDFs up to 8 MB, optionally stored in Google Drive first. Text via pypdf, tables kept as markdown so columns survive, images indexed as metadata pointers only.
- **Chunking:** 400-word windows with 60-word overlap.
- **Embeddings and store:** Pinecone integrated index with hosted embeddings (`llama-text-embed-v2`) when `PINECONE_API_KEY` is set; otherwise local Chroma with its default embeddings. Switch with `VECTOR_DB=auto|pinecone|chroma`.
- **Retrieval and answer:** general questions go straight to the LLM. Questions about documents try the LLM, then top-k PDF chunks with a strict "reply NOT_FOUND if not in the notes" prompt, then web search, then the agent memory store. The response returns the `source` and the `path` taken.
- **Upload summary:** each upload is summarised in 5 to 8 bullets on ingest.

### Platform pieces

- **Auth:** JWT access tokens (15 min) and refresh tokens (7 days) with rotation, role claims (`admin` / `user`) for RBAC, OAuth2 password flow endpoint. Credentials come from environment variables only.
- **Guardrails:** keyword-based input filter (prompt-injection phrases, pasted secrets, 4000-char limit) and output redaction of secret patterns plus length cap.
- **Rate limiting:** in-memory sliding window per client IP, returns `429` with `Retry-After`.
- **MCP:** `search_web` and `fetch_page` exposed as an MCP tool server, the same functions the researcher uses.
- **Observability:** LangSmith tracing (enabled through `LANGCHAIN_*` env vars), request logging middleware, supervisor hop log.
- **Optional infra (off by default, app works without it):** Kafka events (`pdf.uploaded`, `chat.asked`) with retry, Redis for refresh-token state, Neo4j for the agent routing graph. `docker-compose.yml` starts Redpanda, Redis and Neo4j.
- **Services:** the API (8002), auth (8003), PDF/Drive (8005) and an optional gateway (8004) are separate FastAPI processes in one codebase.

---

## Tech stack

Python 3.11 · LangGraph · LangChain · LangSmith · FastAPI · Pinecone · Chroma · pypdf / pdfplumber · PyJWT · MCP Python SDK · DuckDuckGo search · Kafka (Redpanda) · Redis · Neo4j · Docker · GitHub Actions · pytest

LLM providers: OpenAI, Anthropic, Ollama, Azure OpenAI, Amazon Bedrock (one factory, chosen by `LLM_PROVIDER`).

---

## Run locally

```bash
git clone https://github.com/aabGit/Multi-Agent-Orchestrator.git
cd Multi-Agent-Orchestrator
python3.11 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env        # set LLM_PROVIDER and its API key, JWT_SECRET, AUTH_USERNAME / AUTH_PASSWORD
```

Start the services:

```bash
python -m orchestrator.microservices   # API :8002, auth :8003, PDF :8005
# or just the main API
python -m orchestrator.api
```

Try it:

```bash
# CLI: run the agent team on one task
python -m orchestrator.cli "Write a short architecture summary for a multi-agent system"

# API docs
open http://127.0.0.1:8002/docs
```

Main endpoints: `POST /auth/login`, `POST /run`, `POST /upload`, `POST /chat`, `POST /summarize`, `GET /graph`, WebSocket chat at `/ws/chat`.

Optional infra: `docker compose up`, then set `KAFKA_ENABLED`, `REDIS_ENABLED` or `NEO4J_ENABLED` to `true`.

MCP tool server: `orchestrator-mcp`.

Tests: `pytest` (also run in CI on every push).

---

## Design decisions and trade-offs

**Supervisor pattern, not a free-for-all swarm.** One node owns routing, so every hand-off is a logged decision with a reason. Easier to debug, trace and put limits on. Trade-off: an extra LLM call per hop, and the supervisor is a single point of judgement.

**Shared typed state instead of agent-to-agent messages.** Agents read and write one whiteboard. Simple to inspect and test; the cost is that the snapshot sent to the supervisor has to be trimmed (800 chars per field) to control tokens.

**Hard turn limit.** `MAX_TURNS` caps cost and latency and stops writer/reviewer loops. Trade-off: a hard task can end before the reviewer approves.

**Cheapest source first in the chat chain.** General questions never touch retrieval. Document questions escalate only when the previous step answers NOT_FOUND, and the response says which source answered. Trade-off: up to four LLM calls on a full miss.

**Grounding prompt with an explicit NOT_FOUND.** The RAG step must refuse when the chunks do not contain the answer, which cuts hallucinated citations.

**Pluggable vector store and LLM.** Pinecone with hosted embeddings for a managed path, Chroma for zero-cost local runs; five LLM providers behind one factory. Avoids lock-in and keeps tests offline.

**Optional infra degrades gracefully.** Kafka, Redis and Neo4j are off by default and every call falls back to in-memory, so the app and CI run with no Docker.

**Guardrails are deliberately simple.** Keyword filters and regex redaction are cheap and predictable, but not a replacement for a moderation model or policy engine.

**Separate processes for auth, API and PDFs.** Makes service boundaries visible and lets auth evolve independently. Trade-off: more ports and startup steps than a single app.

---

## Status and roadmap

**Working in the code today:** supervisor graph with four agents, PDF ingestion and chunking, Pinecone/Chroma retrieval, tiered chat answer chain, JWT auth with refresh rotation and RBAC, guardrails, rate limiting, MCP tool server, optional Kafka/Redis/Neo4j, unit and API tests in CI.

**Limits to know:** chat history, rate-limit counters and (by default) refresh tokens are in memory and reset on restart. `/run` is synchronous with no streaming. No production deployment config.

**Planned:**

- [ ] Let the researcher agent retrieve from the uploaded PDF knowledge base before searching the web, so the agent team and the RAG pipeline share one knowledge layer.
- [ ] Parse the reviewer's `{"approve": true/false}` and use it as a routing rule, not only as text for the supervisor.
- [ ] Scope local Chroma agent memory per task (task filter and collision-safe ids), and point the memory-store fallback at the same Pinecone namespaces the agents write to.
- [ ] End-to-end test of the graph with a fake LLM, plus a small evaluation set for retrieval quality (hit rate, faithfulness).
- [ ] Stream agent steps to the client and add a LangGraph checkpointer for resumable runs and a human-approval step.
- [ ] Persist chat history in a database.

---

## Project structure

```
src/orchestrator/
  graph.py            LangGraph supervisor graph
  agents.py           supervisor and worker nodes
  state.py            shared typed state
  llm.py              LLM provider factory
  tools.py            web search and page fetch
  mcp_server.py       MCP tool server
  rag.py              vector memory and PDF retrieval
  pinecone_store.py   Pinecone integrated index helper
  pdf_ingest.py       PDF text / table / image extraction and chunking
  chat_pipeline.py    tiered answer chain
  guardrails.py       input checks and output redaction
  auth.py             JWT, refresh rotation, roles
  api.py              main FastAPI app
  auth_service.py     auth service
  pdf_service.py      PDF / Google Drive service
  gateway.py          optional gateway
  microservices.py    starts the local services together
tests/                unit and API tests
```

---

## Security

Secrets are read from environment variables only. `.env` is git-ignored and `.env.example` holds placeholders. Change `JWT_SECRET` and the demo credentials before running anywhere shared.
