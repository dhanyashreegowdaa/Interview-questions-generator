"""
main.py – FastAPI application entry point.

Adds:
  - CORS middleware (permissive for dev; tighten for prod)
  - Global exception handler that always returns JSON (never HTML 500 pages)
  - Structured logging
  - /health endpoint
"""
from __future__ import annotations

import logging
import traceback

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.routes.upload_resume import router as upload_router
from app.routes.generate_questions import router as questions_router

# ── Logging setup ─────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)

# ── App ───────────────────────────────────────────────────────────────────────
app = FastAPI(
    title="AI Resume Interview Generator API",
    description="Generates MNC-level interview questions from a candidate's resume.",
    version="2.0.0",
)

# ── CORS ──────────────────────────────────────────────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],          # tighten to specific origins in production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Global catch-all exception handler ───────────────────────────────────────

@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """
    Last-resort handler — ensures the application NEVER returns an HTML 500 page.
    All unhandled exceptions become a JSON error response.
    """
    tb = traceback.format_exc()
    logger.error("Unhandled exception on %s %s:\n%s", request.method, request.url.path, tb)
    print(f"ERROR: Unhandled exception on {request.method} {request.url.path}: {exc}")
    return JSONResponse(
        status_code=500,
        content={"error": "An unexpected server error occurred. Please try again."},
    )

# ── Routes ────────────────────────────────────────────────────────────────────
app.include_router(upload_router, prefix="/api")
app.include_router(questions_router, prefix="/api")


@app.get("/health", tags=["Health"])
def health_check():
    """Simple liveness probe."""
    return {"status": "ok", "service": "AI Resume Interview Generator"}
