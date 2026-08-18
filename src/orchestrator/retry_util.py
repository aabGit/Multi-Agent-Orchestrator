"""Retry helper for Kafka publish and other flaky I/O. Not an HTTP middleware."""

from __future__ import annotations

import logging
import time
from collections.abc import Callable
from typing import TypeVar

logger = logging.getLogger("orchestrator")
T = TypeVar("T")


def retry_call(fn: Callable[[], T], attempts: int = 3, delay_s: float = 0.2, label: str = "op") -> T:
    last: Exception | None = None
    for n in range(1, attempts + 1):
        try:
            return fn()
        except Exception as exc:  # noqa: BLE001 — teaching retry, then raise
            last = exc
            logger.warning("retry %s attempt=%s error=%s", label, n, exc)
            if n < attempts:
                time.sleep(delay_s * n)
    assert last is not None
    raise last
