"""Supervisor graph.

Every specialist returns to the supervisor. Only the supervisor picks
the next worker. That is the classic LangGraph "orchestrator" pattern.

    START -> supervisor -> researcher|writer|coder|reviewer|finish
                 ^              |
                 +--------------+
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
