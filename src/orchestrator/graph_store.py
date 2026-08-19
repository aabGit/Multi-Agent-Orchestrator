"""Optional Neo4j knowledge graph of supervisor → worker hops.

Chroma/Pinecone answer “what text is similar?”
Neo4j answers “who assigned whom?” — relationships, not embeddings.

Default off (NEO4J_ENABLED=false). Hops still land in an in-memory list so pytest
and a laptop demo work with no Docker. Same pattern as Kafka/Redis.
"""

from __future__ import annotations

import logging
from collections import deque

from orchestrator.config import get_settings

logger = logging.getLogger("orchestrator")
_HOPS: deque[dict] = deque(maxlen=80)


def record_assignment(task: str, src: str, dst: str, turn: int) -> dict:
    hop = {
        "task": (task or "")[:120],
        "src": src,
        "dst": dst,
        "turn": turn,
        "rel": "ASSIGNED",
    }
    settings = get_settings()
    if not settings.neo4j_enabled:
        hop["stored"] = "memory"
        _HOPS.appendleft(hop)
        logger.info("neo4j_disabled hop=%s->%s", src, dst)
        return hop

    try:
        from neo4j import GraphDatabase

        def _write() -> None:
            driver = GraphDatabase.driver(
                settings.neo4j_uri,
                auth=(settings.neo4j_user, settings.neo4j_password),
            )
            try:
                driver.execute_query(
                    """
                    MERGE (s:Agent {name: $src})
                    MERGE (d:Agent {name: $dst})
                    MERGE (t:Task {id: $task})
                    MERGE (s)-[r:ASSIGNED]->(d)
                    SET r.turn = $turn
                    MERGE (t)-[:ROUTED {turn: $turn}]->(d)
                    """,
                    src=src,
                    dst=dst,
                    task=hop["task"] or "task",
                    turn=turn,
                )
            finally:
                driver.close()

        _write()
        hop["stored"] = "neo4j"
        logger.info("neo4j_ok hop=%s->%s", src, dst)
    except Exception as exc:  # noqa: BLE001
        hop["stored"] = "memory"
        hop["error"] = str(exc)[:200]
        logger.error("neo4j_fail error=%s", exc)
    _HOPS.appendleft(hop)
    return hop


def recent_hops(limit: int = 30) -> list[dict]:
    return list(_HOPS)[:limit]


def neighbor_map() -> dict[str, list[str]]:
    """Who the supervisor assigned, from memory (always available)."""
    out: dict[str, list[str]] = {}
    for hop in _HOPS:
        out.setdefault(hop["src"], [])
        if hop["dst"] not in out[hop["src"]]:
            out[hop["src"]].append(hop["dst"])
    return out
