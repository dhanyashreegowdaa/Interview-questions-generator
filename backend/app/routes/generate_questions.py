"""
Route: POST /generate-questions
Takes extracted resume text and returns structured MNC-level interview questions.

Accepts EITHER:
  { "resume_text": "..." }   ← internal format (from /upload-resume response)
  { "text": "..." }          ← simplified external format
"""
from __future__ import annotations

import logging

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, Field, model_validator

from app.ai.llm_client import generate_interview_questions
from app.models import GenerateQuestionsRequest, ResumeQuestions
from app.services.resume_parser import detect_experience_level, detect_projects, detect_skills

logger = logging.getLogger(__name__)
router = APIRouter(tags=["Questions"])


class FlexibleQuestionsRequest(BaseModel):
    """
    Accepts both { "resume_text": "..." } and { "text": "..." } to be
    compatible with the simplified frontend format described in the spec.
    """
    resume_text: str = Field(default="", description="Extracted resume text (primary field).")
    text: str = Field(default="", description="Alias for resume_text (simplified format).")

    @model_validator(mode="after")
    def merge_text_fields(self) -> "FlexibleQuestionsRequest":
        """Use whichever non-empty field is provided."""
        if not self.resume_text and self.text:
            self.resume_text = self.text
        return self


@router.post(
    "/generate-questions",
    response_model=ResumeQuestions,
    summary="Generate MNC-level interview questions from resume text",
    status_code=status.HTTP_200_OK,
)
async def generate_questions(body: FlexibleQuestionsRequest):
    """
    Accepts extracted resume text, runs lightweight analysis to detect
    skills / experience, then calls the LLM to generate structured
    interview questions calibrated to top MNC standards.

    Input (JSON body) – either format works:
        { "resume_text": "John Doe, Python developer..." }
        { "text": "John Doe, Python developer..." }
    """
    resume_text = body.resume_text.strip()

    # ── Validate text presence ────────────────────────────────────────────────
    if not resume_text:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=(
                "No resume text provided. "
                "Send JSON body: {\"resume_text\": \"...\"} or {\"text\": \"...\"}"
            ),
        )

    if len(resume_text) < 50:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=(
                "Resume text is too short (minimum 50 characters). "
                "Please upload a more detailed resume."
            ),
        )

    # ── Lightweight analysis ──────────────────────────────────────────────────
    skills = detect_skills(resume_text)
    experience_level = detect_experience_level(resume_text)
    projects = detect_projects(resume_text)

    logger.info(
        "Generating questions | experience=%s | skills=%d | projects=%d",
        experience_level.value, len(skills), len(projects),
    )

    # ── LLM call ─────────────────────────────────────────────────────────────
    try:
        questions = await generate_interview_questions(
            resume_text=resume_text,
            experience_level=experience_level.value,
            skills=skills,
            projects=projects,
        )
    except ValueError as exc:
        # Covers: missing key, placeholder key, unparseable JSON, rate limit
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        )
    except RuntimeError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(exc),
        )
    except Exception as exc:
        logger.exception("Unexpected error generating questions: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="An unexpected error occurred while generating questions. Please try again.",
        )

    return questions
