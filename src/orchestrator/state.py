from __future__ import annotations

from typing import Literal, TypedDict

AgentName = Literal["researcher", "writer", "coder", "reviewer", "finish"]


class OrchestratorState(TypedDict):
    task: str
    next_agent: AgentName
    notes: str
    draft: str
    code: str
    review: str
    final: str
    log: list[str]
    turn: int


def blank_state(task: str) -> OrchestratorState:
    return {
        "task": task,
        "next_agent": "researcher",
        "notes": "",
        "draft": "",
        "code": "",
        "review": "",
        "final": "",
        "log": [],
        "turn": 0,
    }
