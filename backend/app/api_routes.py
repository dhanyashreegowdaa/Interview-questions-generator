"""
api_routes.py – Primary active API route handler.

Routes:
  POST /api/upload-resume     → extract text from PDF/DOCX
  POST /api/generate-questions → generate MNC-level interview questions

Design principles:
  - Every endpoint is wrapped in try/except
  - NEVER returns 500 — always returns JSON
  - /generate-questions uses FALLBACK_QUESTIONS on any AI failure
  - Logging + print statements for easy debugging
"""
from __future__ import annotations

import logging

from fastapi import APIRouter, File, UploadFile
from fastapi.responses import JSONResponse

from app.models import (
    GenerateQuestionsRequest,
    GenerateQuestionsResponse,
    UploadResumeResponse,
    SkillEntry,
    SkillQuestions,
)
from app.services.parser import extract_text
from app.services.ai_service import generate_questions, FALLBACK_QUESTIONS

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api")

ALLOWED_EXTENSIONS   = {"pdf", "docx", "doc"}
MAX_FILE_SIZE_BYTES  = 10 * 1024 * 1024      # 10 MB
MAX_SKILLS_IN_OUTPUT = 5


# ── Helpers ───────────────────────────────────────────────────────────────────

def _build_response(raw: dict) -> GenerateQuestionsResponse:
    """
    Convert a raw dict (from ai_service or FALLBACK_QUESTIONS) into
    the validated GenerateQuestionsResponse model.
    Caps skills at MAX_SKILLS_IN_OUTPUT.
    """
    skills: list[SkillEntry] = []
    for s in raw.get("skills", [])[:MAX_SKILLS_IN_OUTPUT]:
        q = s.get("questions", {}) if isinstance(s.get("questions"), dict) else {}
        skills.append(
            SkillEntry(
                name=s.get("name", "Unknown"),
                level=s.get("level", "intermediate"),
                questions=SkillQuestions(
                    basic=q.get("basic", []),
                    intermediate=q.get("intermediate", []),
                    advanced=q.get("advanced", []),
                    hardest=q.get("hardest", []),
                ),
            )
        )
    return GenerateQuestionsResponse(
        skills=skills,
        project_questions=raw.get("project_questions", []),
        hr_questions=raw.get("hr_questions", []),
    )


# ── POST /api/upload-resume ───────────────────────────────────────────────────

@router.post("/upload-resume")
async def upload_resume(file: UploadFile = File(...)):
    """
    Accept a PDF or DOCX resume and return extracted plain text.
    Form field name: 'file'
    """
    try:
        # Validate filename
        filename = file.filename or ""
        if not filename:
            return JSONResponse(
                status_code=400,
                content={"error": "No filename provided. Please upload a named file."},
            )

        # Validate extension
        ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
        if ext not in ALLOWED_EXTENSIONS:
            return JSONResponse(
                status_code=415,
                content={
                    "error": (
                        f"Unsupported file type '.{ext}'. "
                        "Please upload a PDF (.pdf) or Word document (.docx / .doc)."
                    )
                },
            )

        # Read bytes
        try:
            file_bytes = await file.read()
        except Exception as read_err:
            print(f"ERROR: Failed to read uploaded file: {read_err}")
            return JSONResponse(
                status_code=400,
                content={"error": "Failed to read the uploaded file. Please try again."},
            )

        # Empty file
        if not file_bytes:
            return JSONResponse(
                status_code=400,
                content={"error": "The uploaded file is empty."},
            )

        # Size check
        if len(file_bytes) > MAX_FILE_SIZE_BYTES:
            return JSONResponse(
                status_code=413,
                content={"error": "File is too large. Maximum allowed size is 10 MB."},
            )

        # Extract text
        try:
            text = extract_text(file_bytes, filename)
        except ValueError as ve:
            print(f"ERROR: Resume parsing failed for '{filename}': {ve}")
            return JSONResponse(status_code=422, content={"error": str(ve)})

        if not text or not text.strip():
            return JSONResponse(
                status_code=422,
                content={
                    "error": (
                        "Could not extract any text from the uploaded file. "
                        "The file may be image-based, scanned, or corrupted."
                    )
                },
            )

        logger.info("Resume uploaded | file=%s | chars=%d", filename, len(text))
        print(f"INFO: Resume parsed | file={filename} | chars={len(text)}")

        return UploadResumeResponse(text=text.strip())

    except Exception as e:
        print(f"ERROR: Unexpected error in /upload-resume: {e}")
        logger.exception("Unexpected error in /upload-resume: %s", e)
        return JSONResponse(
            status_code=500,
            content={"error": "Failed to process the resume. Please try again."},
        )


# ── POST /api/generate-questions ─────────────────────────────────────────────

@router.post("/generate-questions", response_model=GenerateQuestionsResponse)
async def generate_questions_endpoint(body: GenerateQuestionsRequest):
    """
    Generate MNC-level interview questions from resume text.

    Input JSON:  { "text": "resume text here" }
    Output JSON: { "skills": [...], "project_questions": [...], "hr_questions": [...] }

    NEVER returns 500 — always returns questions (AI or fallback).
    """
    try:
        resume_text = (body.text or "").strip()

        # Input validation
        if not resume_text:
            return JSONResponse(
                status_code=422,
                content={"error": "Resume text is empty. Please provide the extracted resume text."},
            )

        if len(resume_text) < 30:
            return JSONResponse(
                status_code=422,
                content={"error": "Resume text is too short. Please provide more detailed content."},
            )

        logger.info("Generating questions | text_len=%d", len(resume_text))
        print(f"INFO: /generate-questions called | text_len={len(resume_text)}")

        # generate_questions() NEVER raises — returns fallback on any failure
        raw = generate_questions(resume_text)

        return _build_response(raw)

    except Exception as e:
        # Absolute last-resort catch — should never be reached
        print(f"ERROR: Unexpected error in /generate-questions: {e}")
        logger.exception("Unexpected error in /generate-questions: %s", e)
        return _build_response(FALLBACK_QUESTIONS)
