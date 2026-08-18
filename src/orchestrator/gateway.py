"""Tiny API gateway: rate-limit + JWT pass-through + proxy to RAG :8002.

This is not AWS API Gateway / Kong. It is one FastAPI process on :8004.
Run: python -m orchestrator.gateway
"""

from __future__ import annotations

import os

import httpx
from dotenv import load_dotenv
from fastapi import FastAPI, Request, Response, WebSocket
from fastapi.middleware.cors import CORSMiddleware

from orchestrator.config import get_settings
from orchestrator.middleware import RequestLogMiddleware, setup_logging
from orchestrator.rate_limit import RateLimitMiddleware

load_dotenv()
setup_logging()

UPSTREAM = os.getenv("GATEWAY_UPSTREAM", "http://127.0.0.1:8002").rstrip("/")

app = FastAPI(title="Lumen API Gateway", version="0.1.0")
app.add_middleware(RateLimitMiddleware, limit=60, window_s=60)
app.add_middleware(RequestLogMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=get_settings().cors_origin_list(),
    allow_methods=["*"],
    allow_headers=["*"],
)

HOP = {"content-encoding", "content-length", "transfer-encoding", "connection"}


@app.get("/health")
def health() -> dict:
    return {"ok": True, "role": "gateway", "upstream": UPSTREAM}


@app.api_route("/{path:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE", "HEAD"])
async def proxy(path: str, request: Request) -> Response:
    url = f"{UPSTREAM}/{path}"
    if request.url.query:
        url = f"{url}?{request.url.query}"
    headers = {
        k: v
        for k, v in request.headers.items()
        if k.lower() not in HOP and k.lower() != "host"
    }
    headers["X-Gateway"] = "lumen"
    body = await request.body()
    async with httpx.AsyncClient(timeout=120.0) as client:
        upstream = await client.request(request.method, url, headers=headers, content=body)
    out_headers = {k: v for k, v in upstream.headers.items() if k.lower() not in HOP}
    out_headers["X-Gateway"] = "lumen"
    return Response(content=upstream.content, status_code=upstream.status_code, headers=out_headers)


@app.websocket("/ws/{path:path}")
async def ws_proxy(websocket: WebSocket, path: str) -> None:
    await websocket.close(code=1008, reason="Use /ws/chat on :8002 with a token in the first message")


def main() -> None:
    import uvicorn

    uvicorn.run(
        "orchestrator.gateway:app",
        host=os.getenv("HOST", "127.0.0.1"),
        port=int(os.getenv("GATEWAY_PORT", "8004")),
        reload=False,
    )


if __name__ == "__main__":
    main()
