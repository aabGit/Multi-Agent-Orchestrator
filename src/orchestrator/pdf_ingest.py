"""PDF upload → text chunks → Chroma or Pinecone.

Sample PDFs are not stored in this repo. They live in Google Drive.
Images from uploads are indexed as RAG pointers only (original bytes, not re-encoded, not written under the project).
Tables: stored as markdown chunks so column structure survives.
Text: word-window chunks. Vectors never hold raw pixels.
"""

from __future__ import annotations

import io
import os
import re
import struct
import tempfile
import zlib
from pathlib import Path

from pypdf import PdfReader
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Image, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from reportlab.pdfgen import canvas

from orchestrator.rag import ingest_pdf_chunks

MAX_PDF_BYTES = 8 * 1024 * 1024
MIXED_SAMPLE_NAME = "mixed-image-table-sample.pdf"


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


def _safe_stem(filename: str) -> str:
    stem = Path(filename).stem
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "_", stem)[:48]
    return cleaned or "doc"


def save_pdf_images(filename: str, data: bytes) -> list[dict]:
    """Keep original image bytes in memory for the RAG pointer. Do not write pdf_assets/."""
    reader = PdfReader(io.BytesIO(data))
    stem = _safe_stem(filename)
    saved: list[dict] = []
    for page_no, page in enumerate(reader.pages, start=1):
        images = getattr(page, "images", None) or []
        for index, image in enumerate(images):
            raw = image.data
            if not raw:
                continue
            name = str(getattr(image, "name", "") or f"img-{index}")
            saved.append(
                {
                    "page": page_no,
                    "path": f"{stem}/p{page_no}_{index}",
                    "bytes": len(raw),
                    "name": name,
                }
            )
    return saved


def extract_pdf_tables(data: bytes) -> list[dict]:
    """Keep tables as markdown, not flattened sentences."""
    tables: list[dict] = []
    try:
        import pdfplumber
    except ImportError:
        return tables
    with pdfplumber.open(io.BytesIO(data)) as pdf:
        for page_no, page in enumerate(pdf.pages, start=1):
            for table in page.extract_tables() or []:
                rows = [[(cell or "").replace("\n", " ").strip() for cell in row] for row in table]
                if not rows:
                    continue
                header = rows[0]
                lines = ["| " + " | ".join(header) + " |", "| " + " | ".join("---" for _ in header) + " |"]
                for row in rows[1:]:
                    padded = row + [""] * (len(header) - len(row))
                    lines.append("| " + " | ".join(padded[: len(header)]) + " |")
                tables.append({"page": page_no, "markdown": "\n".join(lines)})
    return tables


def ingest_pdf_bytes(filename: str, data: bytes) -> dict:
    if len(data) > MAX_PDF_BYTES:
        raise ValueError("PDF is larger than 8 MB")
    if not filename.lower().endswith(".pdf"):
        raise ValueError("Only .pdf files are allowed")
    text = extract_pdf_text(data)
    images = save_pdf_images(filename, data)
    tables = extract_pdf_tables(data)
    chunks: list[str] = []
    parts: list[str] = []
    if text:
        for piece in chunk_text(text):
            chunks.append(piece)
            parts.append("text")
    for table in tables:
        chunks.append(f"[TABLE] page={table['page']}\n{table['markdown']}")
        parts.append("table")
    for image in images:
        chunks.append(
            f"[IMAGE] page={image['page']} name={image['name']} bytes={image['bytes']} "
            "stored_original=true (pixels were not re-encoded; this chunk is a pointer for RAG)"
        )
        parts.append("image")
    if not chunks:
        raise ValueError("No text, tables, or images to index in this PDF")
    ingest_pdf_chunks(filename, chunks, parts)
    return {
        "filename": filename,
        "chunks": len(chunks),
        "text_chunks": parts.count("text"),
        "tables": len(tables),
        "images": len(images),
        "chars": len(text),
        "text": text[:8000],
        "image_paths": [row["path"] for row in images],
    }


def _png_bytes(width: int = 160, height: int = 70) -> bytes:
    """Tiny generated PNG for the sample PDF only. User uploads are never rewritten."""
    rows = []
    for y in range(height):
        row = b"\x00"
        for x in range(width):
            if x < width // 3:
                row += bytes((15, 155, 142))
            elif x < 2 * width // 3:
                row += bytes((212, 160, 23))
            else:
                row += bytes((58, 123, 213))
        rows.append(row)
    raw = zlib.compress(b"".join(rows))
    def chunk(tag: bytes, payload: bytes) -> bytes:
        return struct.pack(">I", len(payload)) + tag + payload + struct.pack(">I", zlib.crc32(tag + payload) & 0xFFFFFFFF)

    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
        + chunk(b"IDAT", raw)
        + chunk(b"IEND", b"")
    )


def generate_mixed_sample_pdf_bytes() -> bytes:
    """One test PDF with prose + a table + an embedded image (TEST-CODE-MIXED)."""
    buf = io.BytesIO()
    png_file = tempfile.NamedTemporaryFile(suffix=".png", delete=False)
    try:
        png_file.write(_png_bytes())
        png_file.close()
        return _build_mixed_sample_pdf(buf, png_file.name)
    finally:
        try:
            os.unlink(png_file.name)
        except OSError:
            pass


def _build_mixed_sample_pdf(buf: io.BytesIO, png_path: str) -> bytes:
    doc = SimpleDocTemplate(buf, pagesize=A4, title="Mixed sample")
    styles = getSampleStyleSheet()
    table = Table(
            [
                ["City", "Landmark", "TEST code"],
                ["Hyderabad", "Charminar", "MIX-HYD"],
                ["Bengaluru", "Cubbon Park", "MIX-BLR"],
                ["Delhi", "Red Fort", "MIX-DEL"],
            ],
            colWidths=[45 * mm, 55 * mm, 40 * mm],
        )
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F9B8E")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#334155")),
                ("FONTNAME", (0, 0), (-1, 0), "Times-Bold"),
                ("FONTNAME", (0, 1), (-1, -1), "Times-Roman"),
                ("BACKGROUND", (0, 1), (-1, -1), colors.HexColor("#F6F1E8")),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    story = [
        Paragraph("TEST-CODE-MIXED — RAG sample with image and table", styles["Title"]),
        Spacer(1, 8),
        Paragraph(
            "This page is for testing multimodal PDF ingest. The paragraphs are chunked as text. "
            "The table is stored as markdown so columns stay together. The colored bar is an embedded "
            "PNG; ingest indexes a pointer to the original image bytes and does not write pdf_assets.",
            styles["BodyText"],
        ),
        Spacer(1, 10),
        Paragraph("City comparison (table)", styles["Heading2"]),
        table,
        Spacer(1, 12),
        Paragraph("Sample figure (image, stored unchanged on ingest)", styles["Heading2"]),
        Image(png_path, width=80 * mm, height=35 * mm),
        Spacer(1, 8),
        Paragraph("Caption: three color bands. RAG should retrieve [IMAGE] plus this caption text.", styles["Italic"]),
    ]
    doc.build(story)
    return buf.getvalue()


def _sample_pdf_bytes(title: str, paragraphs: list[str]) -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    _width, height = A4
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
    return buf.getvalue()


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


def sample_pdf_specs() -> list[tuple[str, str, list[str]]]:
    """TEST-CODE samples. Generated in memory; stored on Google Drive, not in this repo."""
    return [
        ("01-hyderabad-weather.pdf", "Hyderabad weather SAMPLE", ["TEST-CODE-01", "Hyderabad in this file is hot in May, monsoon in July and August, milder in December. Not live weather.", "Biryani is named as local food."]),
        ("02-charminar.pdf", "Charminar SAMPLE", ["TEST-CODE-02", "Charminar has four minarets and stands in Hyderabad old city.", "Laad Bazaar beside Charminar is known for bangles."]),
        ("21-hyderabad-places.pdf", "Hyderabad visiting areas SAMPLE", ["TEST-CODE-21", "Visiting areas: Charminar and old city, Golconda Fort, Hussain Sagar with the Buddha statue, Necklace Road, Chowmahalla Palace, Birla Mandir, and Ramoji Film City.", "Golconda is a hill fort west of the city. Hussain Sagar sits between Hyderabad and Secunderabad."]),
        ("03-rag-notes.pdf", "RAG SAMPLE", ["TEST-CODE-03", "RAG means Retrieval Augmented Generation: chunk, embed, retrieve, then generate.", "This repo uses Chroma or Pinecone."]),
        ("04-langgraph.pdf", "LangGraph SAMPLE", ["TEST-CODE-04", "Project 1 loop: plan, search, ingest, synthesize, critique.", "Critique may send the agent back to search."]),
        ("05-jwt-oauth.pdf", "JWT SAMPLE", ["TEST-CODE-05", "Access JWT lasts 15 minutes. Refresh tokens rotate and old jti cannot be reused.", "Demo user is aleem."]),
        ("06-kafka.pdf", "Kafka SAMPLE", ["TEST-CODE-06", "Kafka publish is optional. KAFKA_ENABLED=false means chat still works without a broker.", "retry_call retries publish three times."]),
        ("22-neo4j.pdf", "Neo4j SAMPLE", ["TEST-CODE-22", "Neo4j stores relationships: supervisor ASSIGNED worker. Chroma stores similar PDF text, not who routed to whom.", "NEO4J_ENABLED=false keeps hops in memory so GET /graph works without Bolt."]),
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


def iter_sample_pdf_bytes() -> list[tuple[str, bytes]]:
    """Build TEST-CODE PDFs in memory. Nothing is written under the project tree."""
    return [(name, _sample_pdf_bytes(title, paras)) for name, title, paras in sample_pdf_specs()]
