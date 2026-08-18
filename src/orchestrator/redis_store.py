"""Optional Redis for refresh-token jti. Falls back to an in-process dict."""

from __future__ import annotations

import logging
import time
from functools import lru_cache

from orchestrator.config import get_settings

logger = logging.getLogger("orchestrator")
_memory: dict[str, dict] = {}


@lru_cache
def _client():
    settings = get_settings()
    if not settings.redis_enabled:
        return None
    try:
        import redis

        client = redis.Redis.from_url(
            settings.redis_url,
            socket_connect_timeout=0.4,
            decode_responses=True,
        )
        client.ping()
        logger.info("redis_ok url=%s", settings.redis_url)
        return client
    except Exception as exc:  # noqa: BLE001
        logger.warning("redis_off error=%s", exc)
        return None


def save_refresh(jti: str, username: str, ttl_s: int) -> str:
    backend = "redis"
    client = _client()
    if client is None:
        _memory[jti] = {"sub": username, "exp": time.time() + ttl_s}
        backend = "memory"
    else:
        client.setex(f"refresh:{jti}", ttl_s, username)
    return backend


def pop_refresh(jti: str) -> str | None:
    client = _client()
    if client is None:
        row = _memory.pop(jti, None)
        return None if not row else str(row.get("sub"))
    key = f"refresh:{jti}"
    username = client.get(key)
    if username:
        client.delete(key)
        return str(username)
    return None
