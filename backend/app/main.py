"""Phish-Mark-ML application entry point (unified API + frontend server).

Run from the `backend` directory:

    uvicorn app.main:app --host 0.0.0.0 --port 8000

Interactive API docs: http://127.0.0.1:8000/docs
"""

from __future__ import annotations

import os
from contextlib import asynccontextmanager
from pathlib import Path
from typing import AsyncIterator

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.api.routes import router
from app.db.database import init_db

FRONTEND_DIR = Path(__file__).resolve().parents[2]
ALLOWED_DOWNLOADS = {"PhishMark-ML_Minor_Project_Report.docx"}

# Local development origins; production deployments serve frontend + API from the
# same origin, or specify comma-separated origins via ALLOWED_ORIGINS.
DEV_ORIGINS = [
    "http://127.0.0.1:8000",
    "http://localhost:8000",
    "http://127.0.0.1:5500",
    "http://localhost:5500",
    "http://127.0.0.1:3000",
    "http://localhost:3000",
    "http://127.0.0.1:8080",
    "http://localhost:8080",
    "null",
]

_env_origins = os.environ.get("ALLOWED_ORIGINS", "").strip()
CORS_ORIGINS = (
    [o.strip() for o in _env_origins.split(",") if o.strip()]
    if _env_origins
    else DEV_ORIGINS
)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Ensure the SQLite scan-history schema exists at startup."""
    init_db()
    yield


app = FastAPI(
    title="Phish-Mark-ML API",
    description="Watermarking and Machine Learning Framework for High-Accuracy "
    "Detection of AI-Generated Phishing Emails.",
    version="0.2.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=False,
    allow_methods=["GET", "POST", "DELETE"],
    allow_headers=["*"],
)

app.include_router(router)


@app.get("/api")
def api_root() -> dict:
    """Return API metadata and available endpoint paths."""
    return {
        "name": "Phish-Mark-ML API",
        "endpoints": {
            "/api/health": "GET",
            "/api/scan": "POST",
            "/api/email/scan": "POST",
            "/api/watermark/scan": "POST",
            "/api/history": "GET",
            "/api/history/{scan_id}": "GET, DELETE",
        },
        "docs": "/docs",
    }


for _static_dir in ("css", "js", "assets"):
    _dir_path = FRONTEND_DIR / _static_dir
    if _dir_path.is_dir():
        app.mount(f"/{_static_dir}", StaticFiles(directory=str(_dir_path)), name=_static_dir)


@app.get("/", include_in_schema=False)
def serve_index():
    """Serve the frontend landing page when present, else API info."""
    index_file = FRONTEND_DIR / "index.html"
    if index_file.is_file():
        return FileResponse(str(index_file))
    return JSONResponse(api_root())


@app.get("/{page_name}", include_in_schema=False)
def serve_frontend_page(page_name: str):
    """Safely serve root HTML pages and approved report downloads only."""
    if not page_name or "/" in page_name or "\\" in page_name or ".." in page_name:
        raise HTTPException(status_code=404, detail="Not found")

    if page_name in ALLOWED_DOWNLOADS:
        target = (FRONTEND_DIR / page_name).resolve()
        if target.parent == FRONTEND_DIR.resolve() and target.is_file():
            return FileResponse(str(target))

    if page_name.endswith(".html"):
        target = (FRONTEND_DIR / page_name).resolve()
        if target.parent == FRONTEND_DIR.resolve() and target.is_file():
            return FileResponse(str(target))

    raise HTTPException(status_code=404, detail="Not found")
