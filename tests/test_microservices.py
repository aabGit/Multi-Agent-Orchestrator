from fastapi.testclient import TestClient

from orchestrator.auth_service import app as auth_app
from orchestrator.gateway import app as gateway_app
from orchestrator.pdf_service import app as pdf_app
from orchestrator.config import get_settings


def test_auth_microservice_login_and_me():
    client = TestClient(auth_app)
    assert client.get("/health").json()["service"] == "auth"
    denied = client.get("/auth/me")
    assert denied.status_code == 401
    settings = get_settings()
    login = client.post(
        "/auth/login",
        json={"username": settings.auth_username, "password": settings.auth_password},
    )
    assert login.status_code == 200
    body = login.json()
    assert body["service"] == "auth-8003"
    token = body["access_token"]
    me = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    settings = get_settings()
    assert me.json()["username"] == settings.auth_username
    assert me.json()["role"] == "admin"


def test_pdf_microservice_lists_drive_without_credentials():
    client = TestClient(pdf_app)
    health = client.get("/health").json()
    assert health["service"] == "pdf-store"
    assert health["drive_configured"] is False
    settings = get_settings()
    login = TestClient(auth_app).post(
        "/auth/login",
        json={"username": settings.auth_username, "password": settings.auth_password},
    )
    token = login.json()["access_token"]
    listed = client.get("/sample-pdfs", headers={"Authorization": f"Bearer {token}"})
    assert listed.status_code == 200
    assert listed.json()["configured"] is False
    assert listed.json()["files"] == []
    pushed = client.post("/sample-pdfs/push", headers={"Authorization": f"Bearer {token}"})
    assert pushed.status_code == 400


def test_gateway_health():
    client = TestClient(gateway_app)
    body = client.get("/health").json()
    assert body["role"] == "gateway"
    assert "8002" in body["upstream"]
