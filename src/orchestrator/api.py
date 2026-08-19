from __future__ import annotations

import os

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, File, Form, HTTPException, UploadFile, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response

from orchestrator.auth import (
    TokenPair,
    check_password,
    current_payload,
    current_user,
    issue_tokens,
    require_admin,
    rotate_refresh,
    verify_access,
)
from orchestrator.chat_pipeline import answer_question, summarize_text
from orchestrator.client_logs import add_log, list_logs
from orchestrator.config import get_settings
from orchestrator.graph import TEAM
from orchestrator.guardrails import check_input, sanitize_output
from orchestrator.history_store import (
    append_messages,
    clear_chats,
    create_chat,
    get_chat,
    list_chats,
    save_messages,
)
from orchestrator.graph_store import neighbor_map, recent_hops
from orchestrator.kafka_bus import publish, recent_events
from orchestrator.middleware import RequestLogMiddleware, setup_logging
from orchestrator.drive_pdfs import (
    drive_configured,
    download_drive_pdf,
    ingest_drive_pdfs,
    list_drive_pdfs,
    push_local_sample_pdfs,
    store_user_pdf_on_drive,
)
from orchestrator.pdf_ingest import ingest_pdf_bytes
from orchestrator.concepts import list_concepts
from orchestrator.prompts import list_prompts
from orchestrator.rate_limit import RateLimitMiddleware
from orchestrator.schemas import (
    ChatRequest,
    ClientLogBody,
    FeedbackBody,
    HistoryBody,
    LoginBody,
    MeBody,
    RunRequest,
    SummarizeRequest,
)
from orchestrator.state import blank_state

load_dotenv()
setup_logging()

app = FastAPI(
    title="Multi-Agent Orchestrator",
    version="0.2.0",
    description="JWT/OAuth2, PDF RAG chat, optional Kafka/Neo4j, supervisor graph.",
)
app.add_middleware(RequestLogMiddleware)
app.add_middleware(RateLimitMiddleware, limit=get_settings().rate_limit_per_minute, window_s=60)
app.add_middleware(
    CORSMiddleware,
    allow_origins=get_settings().cors_origin_list(),
    allow_methods=["*"],
    allow_headers=["*"],
)


def _pair_dict(pair: TokenPair) -> dict:
    return {
        "access_token": pair.access_token,
        "refresh_token": pair.refresh_token,
        "token_type": pair.token_type,
        "expires_in": pair.expires_in,
    }


@app.get("/health")
def health() -> dict:
    settings = get_settings()
    return {
        "ok": True,
        "env": settings.app_env,
        "public_url": settings.public_url,
        "neo4j_enabled": settings.neo4j_enabled,
    }


@app.get("/catalog/apis")
def catalog_apis(_admin: str = Depends(require_admin)) -> dict:
    """Admin catalog of Project 2 HTTP APIs (also see /docs). Sample URLs only."""
    settings = get_settings()
    return {
        "env": settings.app_env,
        "public_url": settings.public_url,
        "docs": settings.public_url.rstrip("/") + "/docs",
        "public": [
            {"method": "GET", "path": "/health", "fn": "health"},
            {"method": "POST", "path": "/auth/login", "fn": "login_json"},
            {"method": "POST", "path": "/auth/sso", "fn": "sso_login"},
            {"method": "POST", "path": "/oauth2/token", "fn": "oauth2_token"},
        ],
        "microservices": [
            {"name": "research-agent", "port": 8001, "job": "web research loop (other repo)", "entry": "python -m research_agent.api"},
            {"name": "orchestrator-rag", "port": 8002, "job": "PDF RAG chat + supervisor /run", "entry": "python -m orchestrator.api"},
            {"name": "orchestrator-auth", "port": 8003, "job": "JWT login and refresh only", "entry": "python -m orchestrator.auth_service"},
            {"name": "orchestrator-pdf", "port": 8005, "job": "Google Drive PDF store", "entry": "python -m orchestrator.pdf_service"},
            {"name": "lumen-gateway", "port": 8004, "job": "optional API gateway (rate limit + proxy to 8002)", "entry": "python -m orchestrator.gateway"},
        ],
        "run_all": "python -m orchestrator.microservices",
        "oauth2": {
            "password_grant": "POST /oauth2/token grant_type=password username password",
            "refresh_grant": "POST /oauth2/token grant_type=refresh_token refresh_token=...",
            "header": "Authorization: Bearer <access_token>",
        },
        "protected": [
            {"method": "GET", "path": "/auth/me", "fn": "auth_me"},
            {"method": "GET", "path": "/catalog/apis", "fn": "catalog_apis", "rbac": "admin"},
            {"method": "GET", "path": "/prompts", "fn": "prompts"},
            {"method": "GET", "path": "/concepts", "fn": "concepts"},
            {"method": "GET", "path": "/events", "fn": "kafka_events", "rbac": "admin"},
            {"method": "GET", "path": "/sample-pdfs", "fn": "sample_pdfs"},
            {"method": "POST", "path": "/sample-pdfs/push", "fn": "push_sample_pdfs"},
            {"method": "GET", "path": "/sample-pdfs/{file_id}", "fn": "download_sample"},
            {"method": "POST", "path": "/upload", "fn": "upload_pdfs"},
            {"method": "POST", "path": "/chat", "fn": "chat"},
            {"method": "WS", "path": "/ws/chat", "fn": "ws_chat"},
            {"method": "POST", "path": "/summarize", "fn": "summarize"},
            {"method": "GET", "path": "/chats", "fn": "chats_list"},
            {"method": "POST", "path": "/chats", "fn": "chats_create"},
            {"method": "GET", "path": "/chats/{id}", "fn": "chats_get"},
            {"method": "PUT", "path": "/chats/{id}", "fn": "chats_save"},
            {"method": "DELETE", "path": "/chats", "fn": "chats_clear"},
            {"method": "POST", "path": "/client-logs", "fn": "client_log"},
            {"method": "GET", "path": "/client-logs", "fn": "client_logs_list", "rbac": "admin"},
            {"method": "POST", "path": "/feedback", "fn": "feedback"},
            {"method": "GET", "path": "/graph", "fn": "graph_hops"},
            {"method": "POST", "path": "/run", "fn": "run"},
        ],
    }


@app.post("/auth/login")
def login_json(body: LoginBody) -> dict:
    if not check_password(body.username, body.password):
        raise HTTPException(status_code=401, detail="Bad username or password")
    return _pair_dict(issue_tokens(body.username.strip().lower()))


@app.post("/auth/sso")
def sso_login(body: LoginBody) -> dict:
    """Same IdP as /auth/login. Not Google / Okta. SSO for the React host."""
    if not check_password(body.username, body.password):
        raise HTTPException(status_code=401, detail="Bad username or password")
    pair = _pair_dict(issue_tokens(body.username.strip().lower()))
    pair["sso"] = "lumen-idp"
    pair["note"] = "OAuth2 password grant as SSO against this app, not Google"
    return pair


@app.get("/auth/me")
def auth_me(payload: dict = Depends(current_payload)) -> MeBody:
    settings = get_settings()
    return MeBody(
        username=str(payload["sub"]),
        role=payload.get("role") or "user",
        env=settings.app_env,
    )


@app.post("/oauth2/token")
def oauth2_token(
    grant_type: str = Form(...),
    username: str = Form(""),
    password: str = Form(""),
    refresh_token: str = Form(""),
) -> dict:
    """OAuth 2.0 token endpoint: password grant + refresh_token grant."""
    if grant_type == "password":
        if not check_password(username, password):
            raise HTTPException(status_code=401, detail="invalid_client")
        return _pair_dict(issue_tokens(username.strip().lower()))
    if grant_type == "refresh_token":
        return _pair_dict(rotate_refresh(refresh_token))
    raise HTTPException(status_code=400, detail="unsupported_grant_type")


@app.get("/prompts")
def prompts(_user: str = Depends(current_user)) -> dict:
    return {"prompts": list_prompts()}


@app.get("/concepts")
def concepts(_user: str = Depends(current_user)) -> dict:
    return {"concepts": list_concepts()}


@app.get("/events")
def kafka_events(_admin: str = Depends(require_admin)) -> dict:
    return {"events": recent_events(), "folder": "google_drive"}


@app.get("/graph")
def graph_hops(_user: str = Depends(current_user)) -> dict:
    """Supervisor → worker assignments. Neo4j when enabled, else in-memory hops."""
    settings = get_settings()
    return {
        "purpose": "relationships (who assigned whom), not similar text",
        "vs_chroma": "Chroma/Pinecone retrieve chunks. Neo4j stores ASSIGNED/ROUTED edges.",
        "neo4j_enabled": settings.neo4j_enabled,
        "hops": recent_hops(),
        "neighbors": neighbor_map(),
    }


@app.get("/sample-pdfs")
def sample_pdfs(_user: str = Depends(current_user)) -> dict:
    if not drive_configured():
        return {
            "files": [],
            "source": "google_drive",
            "configured": False,
            "detail": "Put test PDFs in Google Drive and set GOOGLE_DRIVE_FOLDER_ID plus GOOGLE_DRIVE_CREDENTIALS_FILE.",
        }
    try:
        files = list_drive_pdfs()
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)[:800]) from exc
    return {"files": files, "source": "google_drive", "configured": True, "count": len(files)}


@app.post("/sample-pdfs/push")
def push_sample_pdfs(_user: str = Depends(current_user)) -> dict:
    """Generate TEST-CODE sample PDFs in memory and copy them into the Drive folder."""
    if not drive_configured():
        raise HTTPException(
            status_code=400,
            detail="I cannot open your Gmail Drive from here. Add GOOGLE_DRIVE_FOLDER_ID and GOOGLE_DRIVE_CREDENTIALS_FILE, share that folder with the service account, then call this again.",
        )
    try:
        return push_local_sample_pdfs()
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)[:800]) from exc


@app.post("/sample-pdfs/ingest")
def ingest_sample_pdfs(_user: str = Depends(current_user)) -> dict:
    if not drive_configured():
        raise HTTPException(
            status_code=400,
            detail="Google Drive is not configured. Sample RAG text is extracted from Drive PDFs only.",
        )
    try:
        return ingest_drive_pdfs()
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)[:800]) from exc


@app.get("/sample-pdfs/{file_id}")
def download_sample(file_id: str, _user: str = Depends(current_user)):
    if not drive_configured():
        raise HTTPException(status_code=400, detail="Google Drive is not configured")
    try:
        name, data = download_drive_pdf(file_id)
    except Exception as exc:
        raise HTTPException(status_code=404, detail=str(exc)[:400]) from exc
    return Response(content=data, media_type="application/pdf", headers={"Content-Disposition": f'attachment; filename="{name}"'})


@app.post("/upload")
async def upload_pdfs(
    files: list[UploadFile] = File(...),
    user: str = Depends(current_user),
) -> dict:
    saved = []
    errors = []
    for item in files:
        name = item.filename or "upload.pdf"
        data = await item.read()
        try:
            extracted_text = ""
            if drive_configured():
                stored = store_user_pdf_on_drive(name, data)
                name, data = download_drive_pdf(stored["id"])
                row = ingest_pdf_bytes(name, data)
                extracted_text = row.pop("text", "")
                row["drive_id"] = stored["id"]
                row["stored"] = "google_drive"
                row["source"] = "google_drive"
            else:
                row = ingest_pdf_bytes(name, data)
                extracted_text = row.pop("text", "")
                row["stored"] = "local"
                row["detail"] = "Drive is not configured, so this file was chunked locally only."
            summed = summarize_text(extracted_text)
            row["summary"] = summed["summary"]
            row["summary_source"] = summed["source"]
            saved.append(row)
        except ValueError as exc:
            errors.append({"filename": name, "error": str(exc)})
    if not saved and errors:
        raise HTTPException(status_code=400, detail=errors)
    kafka = publish("pdf.uploaded", {"user": user, "files": [row["filename"] for row in saved]})
    return {"uploaded": saved, "errors": errors, "kafka": kafka, "summarized": True}


@app.post("/chat")
def chat(body: ChatRequest, user: str = Depends(current_user)) -> dict:
    blocked = check_input(body.question)
    if blocked:
        raise HTTPException(status_code=400, detail=blocked)
    try:
        result = answer_question(body.question)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)[:800]) from exc
    result["answer"] = sanitize_output(str(result.get("answer") or ""))
    kafka = publish("chat.asked", {"user": user, "question": body.question[:200], "source": result["source"]})
    payload = {
        "question": body.question,
        **result,
        "kafka": kafka,
    }
    if body.chat_id:
        append_messages(
            user,
            body.chat_id,
            [
                {"role": "user", "text": body.question},
                {"role": "assistant", "text": result.get("answer") or ""},
            ],
        )
        payload["chat_id"] = body.chat_id
    return payload


@app.post("/summarize")
def summarize(body: SummarizeRequest, user: str = Depends(current_user)) -> dict:
    blocked = check_input(body.text)
    if blocked:
        raise HTTPException(status_code=400, detail=blocked)
    try:
        result = summarize_text(body.text)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)[:800]) from exc
    result["summary"] = sanitize_output(str(result.get("summary") or ""))
    add_log(user, "info", "summarize", {"chars": len(body.text or "")})
    return result


@app.get("/chats")
def chats_list(user: str = Depends(current_user)) -> dict:
    return {"chats": list_chats(user)}


@app.post("/chats")
def chats_create(user: str = Depends(current_user)) -> dict:
    return create_chat(user)


@app.get("/chats/{chat_id}")
def chats_get(chat_id: str, user: str = Depends(current_user)) -> dict:
    chat = get_chat(user, chat_id)
    if not chat:
        raise HTTPException(status_code=404, detail="Unknown chat")
    return chat


@app.put("/chats/{chat_id}")
def chats_save(chat_id: str, body: HistoryBody, user: str = Depends(current_user)) -> dict:
    return save_messages(user, chat_id, [m.model_dump() for m in body.messages], body.title or None)


@app.delete("/chats")
def chats_clear(user: str = Depends(current_user)) -> dict:
    return {"ok": True, "deleted": clear_chats(user)}


@app.post("/feedback")
def feedback(body: FeedbackBody, user: str = Depends(current_user)) -> dict:
    add_log(user, "info", "feedback", {"vote": body.vote, "chat_id": body.chat_id})
    return {"ok": True, "vote": body.vote}


@app.post("/client-logs")
def client_log(body: ClientLogBody, user: str = Depends(current_user)) -> dict:
    return add_log(user, body.level, body.message, body.meta)


@app.get("/client-logs")
def client_logs_list(_admin: str = Depends(require_admin)) -> dict:
    return {"logs": list_logs()}


@app.websocket("/ws/chat")
async def ws_chat(websocket: WebSocket) -> None:
    """Browser cannot set Authorization on the WS handshake. First JSON must include token."""
    await websocket.accept()
    try:
        first = await websocket.receive_json()
        token = str(first.get("token") or "")
        user = verify_access(token)
        await websocket.send_json({"ok": True, "user": user, "type": "ready"})
        while True:
            msg = await websocket.receive_json()
            kind = msg.get("type") or "chat"
            if kind == "chat":
                question = str(msg.get("question") or "")
                blocked = check_input(question)
                if blocked:
                    await websocket.send_json({"type": "error", "detail": blocked})
                    continue
                result = answer_question(question)
                result["answer"] = sanitize_output(str(result.get("answer") or ""))
                chat_id = str(msg.get("chat_id") or "")
                if chat_id:
                    append_messages(
                        user,
                        chat_id,
                        [
                            {"role": "user", "text": str(msg.get("question") or "")},
                            {"role": "assistant", "text": result.get("answer") or ""},
                        ],
                    )
                await websocket.send_json({"type": "answer", **result, "chat_id": chat_id})
            elif kind == "summarize":
                result = summarize_text(str(msg.get("text") or ""))
                await websocket.send_json({"type": "summary", **result})
            else:
                await websocket.send_json({"type": "error", "detail": "unknown type"})
    except WebSocketDisconnect:
        return
    except Exception as exc:  # noqa: BLE001
        try:
            await websocket.send_json({"type": "error", "detail": str(exc)[:400]})
            await websocket.close()
        except Exception:  # noqa: BLE001
            return


@app.post("/run")
def run(body: RunRequest, _user: str = Depends(current_user)) -> dict:
    final = TEAM.invoke(blank_state(body.task))
    return {
        "task": final["task"],
        "final": final.get("final") or final.get("draft"),
        "code": final.get("code"),
        "review": final.get("review"),
        "log": final.get("log"),
        "turns": final.get("turn"),
        "graph": {"hops": recent_hops(12), "neighbors": neighbor_map()},
    }


def main() -> None:
    import uvicorn

    uvicorn.run(
        "orchestrator.api:app",
        host=os.getenv("HOST", "127.0.0.1"),
        port=int(os.getenv("PORT", "8002")),
        reload=False,
    )


if __name__ == "__main__":
    main()
