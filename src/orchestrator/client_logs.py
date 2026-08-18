"""Frontend + backend client log sink (ring buffer)."""

from __future__ import annotations

from collections import deque
from datetime import datetime, timezone

_LOGS: deque[dict] = deque(maxlen=200)


def add_log(user: str, level: str, message: str, meta: dict | None = None) -> dict:
    row = {
        "at": datetime.now(timezone.utc).isoformat(),
        "user": user,
        "level": (level or "info")[:16],
        "message": (message or "")[:500],
        "meta": meta or {},
    }
    _LOGS.appendleft(row)
    return row


def list_logs(limit: int = 50) -> list[dict]:
    return list(_LOGS)[:limit]
