"""Start Project 2 Python microservices as separate processes.

Run from VS Code (one terminal):

    python -m orchestrator.microservices

Ports:
  8002 RAG chat + supervisor
  8003 JWT auth
  8005 PDF / Google Drive store
  8004 gateway (only if GATEWAY_ENABLED=true)

Do not start this from Cursor if you are already running the same ports in VS Code.
"""

from __future__ import annotations

import os
from multiprocessing import Process

from dotenv import load_dotenv


def _serve(app_path: str, port: int) -> None:
    import uvicorn

    uvicorn.run(app_path, host=os.getenv("HOST", "127.0.0.1"), port=port, reload=False)


def main() -> None:
    load_dotenv()
    jobs = [
        ("orchestrator.api:app", int(os.getenv("PORT", "8002"))),
        ("orchestrator.auth_service:app", int(os.getenv("AUTH_PORT", "8003"))),
        ("orchestrator.pdf_service:app", int(os.getenv("PDF_PORT", "8005"))),
    ]
    if os.getenv("GATEWAY_ENABLED", "false").strip().lower() in {"1", "true", "yes"}:
        jobs.append(("orchestrator.gateway:app", int(os.getenv("GATEWAY_PORT", "8004"))))

    print("Project 2 Python microservices:")
    for app_path, port in jobs:
        print(f"  {app_path} -> 127.0.0.1:{port}")

    workers = [Process(target=_serve, args=job, daemon=False) for job in jobs]
    for worker in workers:
        worker.start()
    try:
        for worker in workers:
            worker.join()
    except KeyboardInterrupt:
        for worker in workers:
            if worker.is_alive():
                worker.terminate()
        for worker in workers:
            worker.join(timeout=5)


if __name__ == "__main__":
    main()
