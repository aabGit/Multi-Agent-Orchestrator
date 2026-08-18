"""Supervisor graph.

This is the multi-agent rank strategy in action: a single supervisor acts as the
rank manager and decides the next worker. The researchers, writers, coder, and
reviewer do not talk directly to each other; they only update shared state and
return to the supervisor.

    START -> supervisor -> researcher|writer|coder|reviewer|finish
                 ^              |
                 +--------------+

Typical run:
    python -m orchestrator.cli "Write a short architecture summary for a multi-agent system"
"""

from langgraph.graph import END, START, StateGraph

from orchestrator.agents import (
    coder_node,
    finish_node,
    researcher_node,
    reviewer_node,
    route_from_supervisor,
    supervisor_node,
    writer_node,
)
from orchestrator.state import OrchestratorState


def build_graph():
    graph = StateGraph(OrchestratorState)
    graph.add_node("supervisor", supervisor_node)
    graph.add_node("researcher", researcher_node)
    graph.add_node("writer", writer_node)
    graph.add_node("coder", coder_node)
    graph.add_node("reviewer", reviewer_node)
    graph.add_node("finish", finish_node)

    graph.add_edge(START, "supervisor")
    graph.add_conditional_edges(
        "supervisor",
        route_from_supervisor,
        {
            "researcher": "researcher",
            "writer": "writer",
            "coder": "coder",
            "reviewer": "reviewer",
            "finish": "finish",
        },
    )
    graph.add_edge("researcher", "supervisor")
    graph.add_edge("writer", "supervisor")
    graph.add_edge("coder", "supervisor")
    graph.add_edge("reviewer", "supervisor")
    graph.add_edge("finish", END)
    return graph.compile()


TEAM = build_graph()
