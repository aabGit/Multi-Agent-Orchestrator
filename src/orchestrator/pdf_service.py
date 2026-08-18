"""PDF store microservice: Google Drive only.

Run: python -m orchestrator.pdf_service
Port: 8005

This process stores and lists PDFs. RAG chat stays on :8002.
Auth tokens are the same JWT secret as :8003 / :8002.
"""

from __future__ import annotations

import os

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response

from orchestrator.auth import current_user
from orchestrator.config import get_settings
from orchestrator.drive_pdfs import (
    drive_configured,
    download_drive_pdf,
    list_drive_pdfs,
    push_local_sample_pdfs,
    store_user_pdf_on_drive,
)
from orchestrator.middleware import RequestLogMiddleware, setup_logging

load_dotenv()
setup_logging()

app = FastAPI(title="Orchestrator PDF Store", version="0.1.0")
app.add_middleware(RequestLogMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=get_settings().cors_origin_list(),
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health() -> dict:
    return {
        "ok": True,
        "service": "pdf-store",
        "port": int(os.getenv("PDF_PORT", "8005")),
        "drive_configured": drive_configured(),
    }


@app.get("/sample-pdfs")
def sample_pdfs(_user: str = Depends(current_user)) -> dict:
    if not drive_configured():
        return {
            "files": [],
            "source": "google_drive",
            "configured": False,
            "service": "pdf-store",
            "detail": "Set GOOGLE_DRIVE_FOLDER_ID and GOOGLE_DRIVE_CREDENTIALS_FILE.",
        }
    try:
        files = list_drive_pdfs()
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)[:800]) from exc
    return {"files": files, "source": "google_drive", "configured": True, "count": len(files), "service": "pdf-store"}


@app.post("/sample-pdfs/push")
def push_sample_pdfs(_user: str = Depends(current_user)) -> dict:
    if not drive_configured():
        raise HTTPException(
            status_code=400,
            detail="Add GOOGLE_DRIVE_FOLDER_ID and GOOGLE_DRIVE_CREDENTIALS_FILE, share the folder with the service account.",
        )
    try:
        result = push_local_sample_pdfs()
    except Exception as orig:
        raise HTTPException(status_code=400, detail=str(orig)[:800]) from orig
    result["service"] = "pdf-store"
    return result


@app.get("/sample-pdfs/{file_id}")
def download_sample(file_id: str, _user: str = Depends(current_user)):
    if not drive_configured():
        raise HTTPException(status_code=400, detail="Google Drive is not configured")
    try:
        name, data = download_drive_pdf(file_id)
    except Exception as orig:
        raise HTTPException(status_code=404, detail=str(orig)[:400]) from orig
    return Response(content=data, media_type="application/pdf", headers={"Content-Disposition": f'attachment; filename="{name}"'})


@app.post("/upload")
async def upload_pdfs(
    files: list[UploadFile] = File(...),
    _user: str = Depends(current_user),
) -> dict:
    if not drive_configured():
        raise HTTPException(status_code=400, detail="Google Drive is not configured")
    saved = []
    errors = []
    for item in files:
        name = item.filename or "upload.pdf"
        data = await item.read()
        try:
            stored = store_user_pdf_on_drive(name, data)
            stored["bytes"] = len(data)
            stored["service"] = "pdf-store"
            saved.append(stored)
        except Exception as orig:
            errors.append({"filename": name, "error": str(orig)[:400]})
    if not saved and errors:
        raise HTTPException(status_code=400, detail=errors)
    return {"uploaded": saved, "errors": errors, "stored": "google_drive", "service": "pdf-store"}


def main() -> None:
    import uvicorn

    uvicorn.run(
        "orchestrator.pdf_service:app",
        host=os.getenv("HOST", "127.0.0.1"),
        port=int(os.getenv("PDF_PORT", "8005")),
        reload=False,
    )


if __name__ == "__main__":
    main()
