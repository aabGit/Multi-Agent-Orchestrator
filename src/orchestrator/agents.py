from __future__ import annotations

import json

from langchain_core.messages import HumanMessage, SystemMessage

from orchestrator.config import get_settings
from orchestrator.graph_store import record_assignment
from orchestrator.llm import get_chat_model
from orchestrator.rag import recall, remember
from orchestrator.state import AgentName, OrchestratorState
from orchestrator.tools import fetch_url, web_search

WORKERS: tuple[AgentName, ...] = ("researcher", "writer", "coder", "reviewer", "finish")


def _parse_json(text: str) -> dict:
    text = text.strip()
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end == -1:
        return {}
    return json.loads(text[start : end + 1])


def supervisor_node(state: OrchestratorState) -> dict:
    """Rank-based supervisor logic.

    This is the key to the multi-agent rank strategy: the supervisor decides the
    next specialist based on the shared task state. Workers do not directly call
    one another; they write to the shared memory and hand control back here.
    """
    settings = get_settings()
    if state.get("turn", 0) >= settings.max_turns:
        record_assignment(state.get("task") or "", "supervisor", "finish", int(state.get("turn") or 0))
        return {"next_agent": "finish", "log": state.get("log", []) + ["supervisor: max turns"]}

    model = get_chat_model(temperature=0)
    snapshot = (
        f"task: {state['task']}\n"
        f"notes: {state.get('notes', '')[:800]}\n"
        f"draft: {state.get('draft', '')[:800]}\n"
        f"code: {state.get('code', '')[:800]}\n"
        f"review: {state.get('review', '')[:800]}\n"
        f"log: {state.get('log', [])[-6:]}"
    )
    response = model.invoke(
        [
            SystemMessage(
                content=(
                    "You are the orchestrator. Pick the next worker.\n"
                    "researcher: gather facts from the web\n"
                    "writer: produce a markdown deliverable\n"
                    "coder: produce Python code if the task needs it\n"
                    "reviewer: critique quality and completeness\n"
                    "finish: we are done\n"
                    "Typical order: researcher -> writer -> reviewer -> (writer again if needed) -> finish.\n"
                    "Use coder only if the user asked for code.\n"
                    'Return JSON only: {"next": "researcher"|"writer"|"coder"|"reviewer"|"finish", "reason": "..."}'
                )
            ),
            HumanMessage(content=snapshot),
        ]
    )
    payload = _parse_json(str(response.content))
    nxt = payload.get("next", "researcher")
    if nxt not in WORKERS:
        nxt = "writer" if state.get("notes") else "researcher"
    reason = payload.get("reason", "")
    log = list(state.get("log") or [])
    log.append(f"supervisor -> {nxt}: {reason}")
    turn = int(state.get("turn") or 0) + 1
    record_assignment(state.get("task") or "", "supervisor", str(nxt), turn)
    return {"next_agent": nxt, "log": log, "turn": turn}


def researcher_node(state: OrchestratorState) -> dict:
    hits = web_search(state["task"])
    pages = []
    for hit in hits[:3]:
        try:
            body = fetch_url(hit["url"])
        except Exception:
            body = hit.get("snippet") or ""
        pages.append(f"### {hit['title']}\n{hit['url']}\n{body[:1500]}")
    notes = "\n\n".join(pages) or "No web results."
    remember(state["task"], "notes", notes)
    model = get_chat_model(temperature=0.2)
    summary = model.invoke(
        [
            SystemMessage(content="Summarize research notes in bullet points with URLs."),
            HumanMessage(content=notes),
        ]
    )
    text = str(summary.content)
    log = list(state.get("log") or [])
    log.append("researcher: collected notes")
    return {"notes": text, "log": log}


def writer_node(state: OrchestratorState) -> dict:
    memory = recall(state["task"])
    model = get_chat_model(temperature=0.3)
    response = model.invoke(
        [
            SystemMessage(
                content="Write a clear markdown deliverable. Use the notes. If review comments exist, address them."
            ),
            HumanMessage(
                content=(
                    f"Task: {state['task']}\n\nNotes:\n{state.get('notes') or memory}\n\n"
                    f"Previous draft:\n{state.get('draft', '')}\n\nReview:\n{state.get('review', '')}"
                )
            ),
        ]
    )
    draft = str(response.content)
    remember(state["task"], "draft", draft)
    log = list(state.get("log") or [])
    log.append("writer: produced draft")
    return {"draft": draft, "log": log}


def coder_node(state: OrchestratorState) -> dict:
    model = get_chat_model(temperature=0.1)
    response = model.invoke(
        [
            SystemMessage(
                content="Write a single, runnable Python module. No explanations outside a top docstring."
            ),
            HumanMessage(
                content=f"Task: {state['task']}\nNotes:\n{state.get('notes', '')}\nReview:\n{state.get('review', '')}"
            ),
        ]
    )
    code = str(response.content)
    remember(state["task"], "code", code)
    log = list(state.get("log") or [])
    log.append("coder: produced code")
    return {"code": code, "log": log}


def reviewer_node(state: OrchestratorState) -> dict:
    model = get_chat_model(temperature=0)
    response = model.invoke(
        [
            SystemMessage(
                content=(
                    "Review the work. List issues. If it is good enough, say APPROVE.\n"
                    'End with JSON: {"approve": true/false}'
                )
            ),
            HumanMessage(
                content=(
                    f"Task: {state['task']}\n\nDraft:\n{state.get('draft', '')}\n\n"
                    f"Code:\n{state.get('code', '')}"
                )
            ),
        ]
    )
    review = str(response.content)
    remember(state["task"], "review", review)
    log = list(state.get("log") or [])
    log.append("reviewer: wrote review")
    return {"review": review, "log": log}


def finish_node(state: OrchestratorState) -> dict:
    final = state.get("draft") or state.get("code") or state.get("notes") or ""
    log = list(state.get("log") or [])
    log.append("finish: packaged deliverable")
    return {"final": final, "log": log, "next_agent": "finish"}


def route_from_supervisor(state: OrchestratorState) -> str:
    return state.get("next_agent") or "researcher"
