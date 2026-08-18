"""PDF upload → text chunks → Chroma or Pinecone.

Call chain when you click Add files:
  api.upload_pdfs → ingest_pdf_bytes → chunk_text → rag.ingest_pdf_chunks
"""

from __future__ import annotations

import io
from pathlib import Path

from pypdf import PdfReader
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

from orchestrator.rag import ingest_pdf_chunks

SAMPLES_DIR = Path(__file__).resolve().parents[2] / "pdfs"
MAX_PDF_BYTES = 8 * 1024 * 1024


def chunk_text(text: str, size: int = 400, overlap: int = 60) -> list[str]:
    words = text.split()
    chunks: list[str] = []
    start = 0
    while start < len(words):
        piece = words[start : start + size]
        if piece:
            chunks.append(" ".join(piece))
        start += size - overlap
    return chunks or [text]


def extract_pdf_text(data: bytes) -> str:
    reader = PdfReader(io.BytesIO(data))
    pages = []
    for page in reader.pages:
        pages.append(page.extract_text() or "")
    return "\n".join(pages).strip()


def ingest_pdf_bytes(filename: str, data: bytes) -> dict:
    if len(data) > MAX_PDF_BYTES:
        raise ValueError("PDF is larger than 8 MB")
    if not filename.lower().endswith(".pdf"):
        raise ValueError("Only .pdf files are allowed")
    text = extract_pdf_text(data)
    if not text:
        raise ValueError("No text in this PDF (scanned images are not supported)")
    chunks = chunk_text(text)
    ingest_pdf_chunks(filename, chunks)
    return {"filename": filename, "chunks": len(chunks), "chars": len(text), "text": text[:8000]}


def _write_sample(path: Path, title: str, paragraphs: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    c = canvas.Canvas(str(path), pagesize=A4)
    width, height = A4
    y = height - 50
    c.setFont("Times-Bold", 16)
    c.drawString(40, y, title)
    y -= 28
    c.setFont("Times-Roman", 11)
    for para in paragraphs:
        for line in _wrap(para, 88):
            if y < 50:
                c.showPage()
                y = height - 50
                c.setFont("Times-Roman", 11)
            c.drawString(40, y, line)
            y -= 16
        y -= 10
    c.save()


def _wrap(text: str, width: int) -> list[str]:
    words = text.split()
    lines: list[str] = []
    current = ""
    for word in words:
        trial = f"{current} {word}".strip()
        if len(trial) > width:
            if current:
                lines.append(current)
            current = word
        else:
            current = trial
    if current:
        lines.append(current)
    return lines


def ensure_sample_pdfs() -> list[dict]:
    """Create 20 small test PDFs. Each has a unique TEST-CODE so RAG is checkable."""
    specs = [
        ("01-hyderabad-weather.pdf", "Hyderabad weather SAMPLE", ["TEST-CODE-01", "Hyderabad in this file is hot in May, monsoon in July and August, milder in December. Not live weather.", "Biryani is named as local food."]),
        ("02-charminar.pdf", "Charminar SAMPLE", ["TEST-CODE-02", "Charminar has four minarets and stands in Hyderabad old city.", "Laad Bazaar beside Charminar is known for bangles."]),
        ("21-hyderabad-places.pdf", "Hyderabad visiting areas SAMPLE", ["TEST-CODE-21", "Visiting areas: Charminar and old city, Golconda Fort, Hussain Sagar with the Buddha statue, Necklace Road, Chowmahalla Palace, Birla Mandir, and Ramoji Film City.", "Golconda is a hill fort west of the city. Hussain Sagar sits between Hyderabad and Secunderabad."]),
        ("03-rag-notes.pdf", "RAG SAMPLE", ["TEST-CODE-03", "RAG means Retrieval Augmented Generation: chunk, embed, retrieve, then generate.", "This repo uses Chroma or Pinecone."]),
        ("04-langgraph.pdf", "LangGraph SAMPLE", ["TEST-CODE-04", "Project 1 loop: plan, search, ingest, synthesize, critique.", "Critique may send the agent back to search."]),
        ("05-jwt-oauth.pdf", "JWT SAMPLE", ["TEST-CODE-05", "Access JWT lasts 15 minutes. Refresh tokens rotate and old jti cannot be reused.", "Demo user is aleem."]),
        ("06-kafka.pdf", "Kafka SAMPLE", ["TEST-CODE-06", "Kafka publish is optional. KAFKA_ENABLED=false means chat still works without a broker.", "retry_call retries publish three times."]),
        ("07-fastapi.pdf", "FastAPI SAMPLE", ["TEST-CODE-07", "Project 2 RAG API listens on port 8002. Auth microservice listens on port 8003.", "Swagger is GET /docs."]),
        ("08-chroma.pdf", "Chroma SAMPLE", ["TEST-CODE-08", "Local vectors live in the .chroma folder. Do not commit it.", "PDF chunks use collection pdf_memory."]),
        ("09-pinecone.pdf", "Pinecone SAMPLE", ["TEST-CODE-09", "Integrated index text field is chunk_text. Indexes are created on first use.", "VECTOR_DB=auto uses Pinecone only if a key is set."]),
        ("10-ollama.pdf", "Ollama SAMPLE", ["TEST-CODE-10", "Cloud host is https://ollama.com. llama3.1 404 means pick a cloud model such as gpt-oss:20b.", "OLLAMA_API_KEY is not a Pinecone key."]),
        ("11-mcp.pdf", "MCP SAMPLE", ["TEST-CODE-11", "MCP is a USB port for tools. mcp_server.py wraps web_search and fetch_url.", "This project uses MCPServer, not FastMCP."]),
        ("12-supervisor.pdf", "Supervisor SAMPLE", ["TEST-CODE-12", "Workers always return to the supervisor. That is a hub, not a swarm.", "MAX_TURNS is the brake."]),
        ("13-venv.pdf", "Python venv SAMPLE", ["TEST-CODE-13", "Each project has its own .venv. Never commit .venv or .env.", "Install with pip install -e \".[dev]\"."]),
        ("14-docker.pdf", "Docker SAMPLE", ["TEST-CODE-14", "Dockerfile packages the FastAPI app. That is not a SageMaker or EKS deploy.", "HOST=0.0.0.0 inside the container."]),
        ("15-microservices.pdf", "Microservices SAMPLE", ["TEST-CODE-15", "Python microservices here: auth on 8003, orchestrator RAG on 8002, research agent on 8001.", "They talk with HTTP JSON and a shared JWT secret."]),
        ("16-embeddings.pdf", "Embeddings SAMPLE", ["TEST-CODE-16", "An embedding is a list of numbers. Similar text sits nearby in vector space.", "That is why RAG can find TEST-CODE lines."]),
        ("17-tokens.pdf", "Tokens SAMPLE", ["TEST-CODE-17", "Tokens are billing units and context-window units, not GitHub tokens.", "Shorter notes cost less."]),
        ("18-langchain.pdf", "LangChain SAMPLE", ["TEST-CODE-18", "get_chat_model in llm.py is the only vendor door. Nodes never import OpenAI directly.", "Providers: openai, anthropic, ollama, azure, bedrock."]),
        ("19-pytest.pdf", "Pytest SAMPLE", ["TEST-CODE-19", "pytest in this repo does not need a live LLM key.", "Auth tests login as aleem then call GET /prompts with Bearer."]),
        ("20-git-secrets.pdf", "Git SAMPLE", ["TEST-CODE-20", "Never commit .env, API keys, or JWT secrets.", "Commit .env.example only."]),
    ]
    rows = []
    SAMPLES_DIR.mkdir(parents=True, exist_ok=True)
    for name, title, paras in specs:
        path = SAMPLES_DIR / name
        _write_sample(path, title, paras)
        rows.append({"filename": name, "url": f"/sample-pdfs/{name}"})
    return rows
