"""Per-user chat history. In-memory; dies with the process (not Postgres)."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

_CHATS: dict[str, list[dict]] = {}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def list_chats(user: str) -> list[dict]:
    rows = []
    for chat in _CHATS.get(user, []):
        count = len(chat["messages"])
        if count == 0:
            continue
        rows.append(
            {
                "id": chat["id"],
                "title": chat["title"],
                "updated": chat["updated"],
                "count": count,
            }
        )
    rows.sort(key=lambda r: r["updated"], reverse=True)
    return rows


def create_chat(user: str, title: str = "New chat") -> dict:
    chat = {
        "id": uuid.uuid4().hex[:12],
        "title": title[:80] or "New chat",
        "messages": [],
        "updated": _now(),
    }
    _CHATS.setdefault(user, []).append(chat)
    return {"id": chat["id"], "title": chat["title"], "updated": chat["updated"], "count": 0}


def get_chat(user: str, chat_id: str) -> dict | None:
    for chat in _CHATS.get(user, []):
        if chat["id"] == chat_id:
            return chat
    return None


def save_messages(user: str, chat_id: str, messages: list[dict], title: str | None = None) -> dict:
    chat = get_chat(user, chat_id)
    if not chat:
        created = create_chat(user, title or "Chat")
        chat_id = created["id"]
        chat = get_chat(user, chat_id)
    assert chat is not None
    chat["messages"] = messages[-80:]
    if title:
        chat["title"] = title[:80]
    elif messages and chat["title"] in {"New chat", ""}:
        first = next((m["text"] for m in messages if m.get("role") == "user"), "")
        if first:
            chat["title"] = first.strip()[:48]
    chat["updated"] = _now()
    return {"id": chat["id"], "title": chat["title"], "updated": chat["updated"], "count": len(chat["messages"])}


def append_messages(user: str, chat_id: str, extra: list[dict], title: str | None = None) -> dict:
    chat = get_chat(user, chat_id)
    existing = list(chat["messages"]) if chat else []
    return save_messages(user, chat_id, existing + extra, title)


def clear_chats(user: str) -> int:
    n = len(_CHATS.get(user, []))
    _CHATS[user] = []
    return n
