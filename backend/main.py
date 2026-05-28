"""
main.py — FastAPI application entry point
Endpoints:
  GET  /         — serves the frontend UI
  GET  /health   — server + dependency status
  GET  /formats  — supported conversion map
  POST /convert/ — upload file + command → download converted file
"""

import os
import uuid
import requests as http_requests

from fastapi import FastAPI, File, Form, HTTPException, UploadFile, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from dotenv import load_dotenv

from converter import convert_file
from intent_detector import detect_intent
from utils import (
    get_file_extension,
    get_formats_map,
    is_conversion_supported,
    is_file_too_large,
    cleanup_file,
)

load_dotenv()

# ── Config ────────────────────────────────────────────────────────────────────
UPLOAD_DIR       = os.getenv("UPLOAD_DIR", "uploads")
OUTPUT_DIR       = os.getenv("OUTPUT_DIR", "outputs")
MAX_FILE_SIZE_MB = int(os.getenv("MAX_FILE_SIZE_MB", "50"))
OLLAMA_URL       = os.getenv("OLLAMA_URL", "http://localhost:11434")
LIBREOFFICE_PATH = os.getenv("LIBREOFFICE_PATH", r"C:\Program Files\LibreOffice\program\soffice.exe")

os.makedirs(UPLOAD_DIR, exist_ok=True)
os.makedirs(OUTPUT_DIR, exist_ok=True)

# Resolve frontend path (works whether running from /backend or project root)
BACKEND_DIR  = os.path.dirname(os.path.abspath(__file__))
FRONTEND_DIR = os.path.join(BACKEND_DIR, "..", "frontend")
FRONTEND_DIR = os.path.normpath(FRONTEND_DIR)

# ── App ───────────────────────────────────────────────────────────────────────
app = FastAPI(
    title="AI File Converter",
    description="Convert files using natural language commands, powered by TinyLlama locally.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["Content-Disposition"],  # Required so frontend can read filename
)


# ── Background cleanup ────────────────────────────────────────────────────────
def _cleanup(input_path: str, output_path: str) -> None:
    """Delete temp files after response is sent."""
    cleanup_file(input_path)
    cleanup_file(output_path)


# ── Serve Frontend Static Files ──────────────────────────────────────────────
# Mount static assets (CSS, JS) — both /static (legacy) and root-level for Vercel compat
app.mount("/static", StaticFiles(directory=FRONTEND_DIR), name="static")


# ── Routes ────────────────────────────────────────────────────────────────────

@app.get("/", response_class=HTMLResponse, include_in_schema=False)
def serve_ui():
    """Serve the frontend index.html at the root URL."""
    index_path = os.path.join(FRONTEND_DIR, "index.html")
    with open(index_path, "r", encoding="utf-8") as f:
        return HTMLResponse(content=f.read())


@app.get("/health", summary="Health check")
def health():
    """Returns server status and whether Ollama + LibreOffice are reachable."""
    ollama_ok = False
    try:
        r = http_requests.get(f"{OLLAMA_URL}/api/tags", timeout=3)
        ollama_ok = r.status_code == 200
    except Exception:
        pass

    libreoffice_ok = os.path.exists(LIBREOFFICE_PATH)

    return {
        "status": "ok",
        "ollama": ollama_ok,
        "libreoffice": libreoffice_ok,
        "libreoffice_path": LIBREOFFICE_PATH,
    }


@app.get("/formats", summary="Supported format map")
def formats():
    """Returns all supported input → output format combinations."""
    return {"supported_conversions": get_formats_map()}


@app.post("/convert/", summary="Convert a file")
async def convert(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    command: str = Form(...),
):
    """
    Upload a file and a natural language command.
    Returns the converted file as a download.
    """
    # ── 1. Read file content ──────────────────────────────────────────────────
    content = await file.read()

    # ── 2. Size check ─────────────────────────────────────────────────────────
    if is_file_too_large(content, MAX_FILE_SIZE_MB):
        raise HTTPException(
            status_code=413,
            detail=f"File too large. Maximum size is {MAX_FILE_SIZE_MB}MB."
        )

    # ── 3. Detect input format ────────────────────────────────────────────────
    original_filename = file.filename or "unknown"
    input_ext = get_file_extension(original_filename)
    if not input_ext:
        raise HTTPException(status_code=400, detail="Could not determine file type from filename.")

    # ── 4. Save upload to disk ────────────────────────────────────────────────
    file_id = str(uuid.uuid4())
    input_path = os.path.join(UPLOAD_DIR, f"{file_id}.{input_ext}")
    with open(input_path, "wb") as f:
        f.write(content)

    # ── 5. Detect target format ───────────────────────────────────────────────
    try:
        target_format = detect_intent(command)
    except ValueError as e:
        cleanup_file(input_path)
        raise HTTPException(status_code=400, detail=str(e))

    # ── 6. Validate format combination ───────────────────────────────────────
    if not is_conversion_supported(input_ext, target_format):
        cleanup_file(input_path)
        raise HTTPException(
            status_code=400,
            detail=(
                f"Cannot convert .{input_ext} → .{target_format}. "
                f"Supported outputs for .{input_ext}: {get_formats_map().get(input_ext, [])}"
            )
        )

    # ── 7. Convert ────────────────────────────────────────────────────────────
    output_path = None
    try:
        output_path = convert_file(input_path, target_format, OUTPUT_DIR)
    except ValueError as e:
        cleanup_file(input_path)
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        cleanup_file(input_path)
        raise HTTPException(status_code=500, detail=f"Conversion failed: {str(e)}")

    # ── 8. Return file + schedule cleanup ─────────────────────────────────────
    background_tasks.add_task(_cleanup, input_path, output_path)

    download_name = f"{os.path.splitext(original_filename)[0]}_converted.{target_format}"

    return FileResponse(
        path=output_path,
        filename=download_name,
        media_type="application/octet-stream",
        headers={"Content-Disposition": f'attachment; filename="{download_name}"'},
    )


# ── Serve frontend static files at root (so ./style.css and ./app.js work) ───
@app.get("/{filename:path}", include_in_schema=False)
def serve_static(filename: str):
    """Fallback: serve frontend files like style.css and app.js from root."""
    file_path = os.path.join(FRONTEND_DIR, filename)
    if os.path.isfile(file_path):
        return FileResponse(file_path)
    # Default to index.html for SPA-like behavior
    index_path = os.path.join(FRONTEND_DIR, "index.html")
    return HTMLResponse(content=open(index_path, "r", encoding="utf-8").read())
