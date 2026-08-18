# Lesson: many agents, one boss

Project 1 was a **single** agent looping on itself. This project is a **team**.

## 1. Why a supervisor?

If every agent can call every other agent, you get a swarm: flexible, but hard to debug.

Here only the **supervisor** chooses the next worker. Specialists do their job and **always return to the supervisor**. That is easy to trace in LangSmith.

```
START → supervisor ⇄ researcher
                   ⇄ writer
                   ⇄ coder
                   ⇄ reviewer
                   → finish → END
```

## 2. Shared state vs private thoughts

`OrchestratorState` is the whiteboard on the wall:

- `notes` from researcher
- `draft` from writer
- `code` from coder
- `review` from reviewer
- `log` so you can see the hand-offs

Agents do not DM each other. They write on the whiteboard.

## 3. RAG as team memory

`remember()` / `recall()` in `rag.py` store the latest notes/draft/code in Pinecone (or local Chroma without a key). If a later turn needs context, the writer can pull it back even if the prompt is long.

## 4. How the supervisor decides

`supervisor_node` sends a **snapshot** of the whiteboard to the LLM and asks for JSON (function-style output, same idea as Project 1's planner):

```json
{ "next": "writer", "reason": "we have notes, need a draft" }
```

`MAX_TURNS` is the safety brake (same idea as research loops in Project 1).

## 5. MCP is still just tools

The researcher uses Python `web_search`. The MCP server wraps the same functions so Cursor can call them. Orchestration and MCP are different layers:

- **LangGraph** = who speaks next
- **MCP** = how tools are exposed to hosts
- **LangChain** = prompt + model objects
- **LangSmith** = traces of every call

## 6. Current repo boundary

This repository is the backend-oriented demo itself. The local service layout in this repo is:

- `python -m orchestrator.api` on port 8002
- `python -m orchestrator.auth_service` on port 8003
- `python -m orchestrator.pdf_service` on port 8005
- optional `python -m orchestrator.gateway` on port 8004

This is a single codebase with multiple local FastAPI processes. It is not a production cloud deployment, and there is no separate research service or GraphQL service implemented here.

## 7. Exercises

1. Run a task and read the dispatch `log`. That log _is_ the lesson.
2. Force the supervisor to skip coder unless the word `python` is in the task (hint: add an `if` before the LLM call).
3. Add a `fact_checker` worker and a new edge back to supervisor.
4. Point LangSmith at the project and compare traces across runs.

You now have the Phase-2 backend shape: Python 3.11, LangGraph graphs, LLM layer (including Azure/Bedrock _if you have accounts_), MCP tools, RAG memory, and LangSmith observability.

## 8. JWT, Kafka, and optional local services

- Login: `POST /auth/login` or OAuth2 `POST /oauth2/token`. Demo credentials are configured through environment variables; see `.env.example` for the required keys.
- Access JWT 15 minutes. Refresh token rotates (`rotate_refresh`).
- `RequestLogMiddleware` logs every request. `retry_call` retries Kafka publish. Kafka is off unless `KAFKA_ENABLED=true`.
- Redis is optional for refresh-token state and falls back to in-memory storage when disabled.
- PDF list of APIs: `GET /catalog/apis` and `/docs`.
- The API, auth, PDF, and optional gateway services are separate local processes in the same repository; they are not independently deployed production services.
