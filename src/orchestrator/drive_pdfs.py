"""Sample test PDFs live in a Google Drive folder. RAG text is extracted from those files only."""

from __future__ import annotations

import io
from typing import Any

from orchestrator.config import get_settings
from orchestrator.pdf_ingest import ingest_pdf_bytes


def drive_configured() -> bool:
    settings = get_settings()
    return bool(settings.google_drive_folder_id.strip() and settings.google_drive_credentials_file.strip())


def _service(write: bool = False):
    settings = get_settings()
    if not drive_configured():
        raise RuntimeError(
            "Google Drive is not configured. Set GOOGLE_DRIVE_FOLDER_ID and GOOGLE_DRIVE_CREDENTIALS_FILE."
        )
    try:
        from google.oauth2 import service_account
        from googleapiclient.discovery import build
        from googleapiclient.http import MediaIoBaseDownload
    except ImportError as exc:
        raise RuntimeError("Install google-api-python-client and google-auth") from exc

    scope = "https://www.googleapis.com/auth/drive" if write else "https://www.googleapis.com/auth/drive.readonly"
    creds = service_account.Credentials.from_service_account_file(
        settings.google_drive_credentials_file,
        scopes=[scope],
    )
    return build("drive", "v3", credentials=creds, cache_discovery=False), MediaIoBaseDownload


def list_drive_pdfs() -> list[dict[str, Any]]:
    service, _ = _service()
    folder = get_settings().google_drive_folder_id.strip()
    query = (
        f"'{folder}' in parents and trashed = false "
        "and mimeType = 'application/pdf'"
    )
    rows: list[dict[str, Any]] = []
    page_token = None
    while True:
        resp = (
            service.files()
            .list(
                q=query,
                fields="nextPageToken, files(id, name, mimeType, modifiedTime, size)",
                pageToken=page_token,
                pageSize=50,
                supportsAllDrives=True,
                includeItemsFromAllDrives=True,
            )
            .execute()
        )
        for item in resp.get("files") or []:
            name = str(item.get("name") or "file.pdf")
            if not name.lower().endswith(".pdf"):
                continue
            rows.append(
                {
                    "id": item["id"],
                    "filename": name,
                    "modified": item.get("modifiedTime") or "",
                    "size": item.get("size") or "",
                    "source": "google_drive",
                }
            )
        page_token = resp.get("nextPageToken")
        if not page_token:
            break
    return rows


def download_drive_pdf(file_id: str) -> tuple[str, bytes]:
    service, media_cls = _service()
    meta = (
        service.files()
        .get(fileId=file_id, fields="id, name, mimeType", supportsAllDrives=True)
        .execute()
    )
    name = str(meta.get("name") or "file.pdf")
    if meta.get("mimeType") != "application/pdf" and not name.lower().endswith(".pdf"):
        raise ValueError("Not a PDF")
    request = service.files().get_media(fileId=file_id, supportsAllDrives=True)
    buf = io.BytesIO()
    downloader = media_cls(buf, request)
    done = False
    while not done:
        _, done = downloader.next_chunk()
    return name, buf.getvalue()


def ingest_drive_pdfs() -> dict[str, Any]:
    """Download every PDF in the configured folder and extract text into RAG."""
    files = list_drive_pdfs()
    uploaded = []
    errors = []
    for item in files:
        try:
            name, data = download_drive_pdf(item["id"])
            row = ingest_pdf_bytes(name, data)
            row.pop("text", None)
            row["drive_id"] = item["id"]
            row["source"] = "google_drive"
            uploaded.append(row)
        except Exception as exc:
            errors.append({"id": item.get("id"), "filename": item.get("filename"), "error": str(exc)[:400]})
    return {
        "source": "google_drive",
        "folder_id": get_settings().google_drive_folder_id,
        "ingested": uploaded,
        "errors": errors,
        "count": len(uploaded),
    }


def push_local_sample_pdfs() -> dict[str, Any]:
    """Generate TEST-CODE sample PDFs in memory and upload them to the Drive folder."""
    from googleapiclient.http import MediaIoBaseUpload

    from orchestrator.pdf_ingest import iter_sample_pdf_bytes

    service, _ = _service(write=True)
    folder = get_settings().google_drive_folder_id.strip()
    existing = {row["filename"]: row["id"] for row in list_drive_pdfs()}
    pushed = []
    errors = []
    for name, data in iter_sample_pdf_bytes():
        try:
            media = MediaIoBaseUpload(io.BytesIO(data), mimetype="application/pdf", resumable=False)
            if name in existing:
                service.files().update(
                    fileId=existing[name],
                    media_body=media,
                    supportsAllDrives=True,
                ).execute()
                action = "updated"
                file_id = existing[name]
            else:
                created = (
                    service.files()
                    .create(
                        body={"name": name, "parents": [folder]},
                        media_body=media,
                        fields="id, name",
                        supportsAllDrives=True,
                    )
                    .execute()
                )
                action = "created"
                file_id = created["id"]
            pushed.append({"filename": name, "id": file_id, "action": action})
        except Exception as exc:
            errors.append({"filename": name, "error": str(exc)[:400]})
    return {
        "source": "google_drive",
        "folder_id": folder,
        "pushed": pushed,
        "errors": errors,
        "count": len(pushed),
        "note": "TEST-CODE samples generated in memory and stored on Google Drive only.",
    }


def store_user_pdf_on_drive(filename: str, data: bytes) -> dict[str, Any]:
    """Save a UI-uploaded PDF into the Drive folder, then return Drive id + name."""
    from googleapiclient.http import MediaIoBaseUpload

    service, _ = _service(write=True)
    folder = get_settings().google_drive_folder_id.strip()
    media = MediaIoBaseUpload(io.BytesIO(data), mimetype="application/pdf", resumable=False)
    created = (
        service.files()
        .create(
            body={"name": filename, "parents": [folder]},
            media_body=media,
            fields="id, name",
            supportsAllDrives=True,
        )
        .execute()
    )
    return {"id": created["id"], "filename": created.get("name") or filename}


def ingest_pdf_from_drive_id(file_id: str) -> dict[str, Any]:
    """Download the Drive file and chunk it (text / tables / original images)."""
    name, data = download_drive_pdf(file_id)
    row = ingest_pdf_bytes(name, data)
    row.pop("text", None)
    row["drive_id"] = file_id
    row["source"] = "google_drive"
    return row
