"""
Route: POST /upload-resume
Accepts a PDF or DOCX file and returns extracted text + metadata.
"""
from __future__ import annotations

import logging

from fastapi import APIRouter, File, HTTPException, UploadFile, status

from app.config import get_settings
from app.models import ResumeTextResponse
from app.services.resume_parser import parse_resume

logger = logging.getLogger(__name__)
router = APIRouter(tags=["Resume"])
_settings = get_settings()

ALLOWED_EXTENSIONS = {"pdf", "docx", "doc"}
ALLOWED_CONTENT_TYPES = {
    "application/pdf",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "application/msword",        # older .doc
    "application/octet-stream",  # browsers sometimes send this for any file
}


@router.post(
    "/upload-resume",
    response_model=ResumeTextResponse,
    summary="Upload a resume (PDF/DOCX) and extract text",
    status_code=status.HTTP_200_OK,
)
async def upload_resume(
    file: UploadFile = File(..., description="PDF or DOCX resume file. Form field name: 'file'."),
):
    """
    Accepts a PDF or DOCX resume via multipart/form-data (field name: **file**),
    extracts clean text, and returns lightweight analysis
    (skill detection, experience level, detected projects).
    """
    # ── Validate filename / extension ─────────────────────────────────────────
    filename = file.filename or ""
    if not filename:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No filename detected. Please upload a named PDF or DOCX file.",
        )

    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail=(
                f"File type '.{ext}' is not supported. "
                "Please upload a PDF (.pdf) or Word document (.docx / .doc)."
            ),
        )

    # ── Warn on unexpected content-type (don't block – extension is the truth) ─
    content_type = file.content_type or ""
    if content_type and content_type not in ALLOWED_CONTENT_TYPES:
        logger.warning(
            "Unexpected content-type '%s' for file '%s' – proceeding by extension.",
            content_type, filename,
        )

    # ── Read file bytes ───────────────────────────────────────────────────────
    try:
        file_bytes = await file.read()
    except Exception as exc:
        logger.exception("Failed to read uploaded file: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Failed to read the uploaded file. Please try again.",
        )

    # ── Size checks ───────────────────────────────────────────────────────────
    if len(file_bytes) == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="The uploaded file is empty. Please upload a valid resume.",
        )

    max_bytes = _settings.max_file_size_mb * 1024 * 1024
    if len(file_bytes) > max_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File size exceeds the {_settings.max_file_size_mb} MB limit.",
        )

    # ── Parse ─────────────────────────────────────────────────────────────────
    try:
        result = parse_resume(file_bytes, filename)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        )
    except Exception as exc:
        logger.exception("Unexpected error parsing resume '%s': %s", filename, exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="An unexpected error occurred while parsing the resume. Please try again.",
        )

    logger.info(
        "Resume parsed | file=%s | chars=%d | skills=%d | projects=%d",
        filename, result["char_count"], len(result["detected_skills"]),
        len(result["detected_projects"]),
    )

    return ResumeTextResponse(**result)
