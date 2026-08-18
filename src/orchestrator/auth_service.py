"""Auth microservice: JWT login, SSO (same IdP), and refresh only.

Run: python -m orchestrator.auth_service
Port: 8003
"""

from __future__ import annotations

import os

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, Form, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from orchestrator.auth import TokenPair, check_password, current_payload, issue_tokens, rotate_refresh
from orchestrator.config import get_settings
from orchestrator.middleware import RequestLogMiddleware, setup_logging
from orchestrator.schemas import LoginBody, MeBody

load_dotenv()
setup_logging()

app = FastAPI(title="Orchestrator Auth Service", version="0.1.0")
app.add_middleware(RequestLogMiddleware)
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
        "service": "auth-8003",
    }


@app.get("/health")
def health() -> dict:
    return {"ok": True, "service": "auth", "port": 8003}


@app.post("/auth/login")
def login_json(body: LoginBody) -> dict:
    if not check_password(body.username, body.password):
        raise HTTPException(status_code=401, detail="Bad username or password")
    return _pair_dict(issue_tokens(body.username.strip().lower()))


@app.post("/auth/sso")
def sso_login(body: LoginBody) -> dict:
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
    if grant_type == "password":
        if not check_password(username, password):
            raise HTTPException(status_code=401, detail="invalid_client")
        return _pair_dict(issue_tokens(username.strip().lower()))
    if grant_type == "refresh_token":
        return _pair_dict(rotate_refresh(refresh_token))
    raise HTTPException(status_code=400, detail="unsupported_grant_type")


def main() -> None:
    import uvicorn

    uvicorn.run(
        "orchestrator.auth_service:app",
        host=os.getenv("HOST", "127.0.0.1"),
        port=int(os.getenv("AUTH_PORT", "8003")),
        reload=False,
    )


if __name__ == "__main__":
    main()
