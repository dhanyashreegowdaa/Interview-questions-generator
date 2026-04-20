"""
models.py – All Pydantic request/response models and shared enums.

Single source of truth used by:
  - routes/upload_resume.py
  - routes/generate_questions.py
  - api_routes.py
  - services/resume_parser.py
  - ai/llm_client.py
"""
from __future__ import annotations

from enum import Enum
from typing import List

from pydantic import BaseModel, Field


# ── Enums ─────────────────────────────────────────────────────────────────────

class ExperienceLevel(str, Enum):
    FRESHER      = "fresher"
    INTERMEDIATE = "intermediate"
    EXPERIENCED  = "experienced"


class SkillLevel(str, Enum):
    BEGINNER     = "beginner"
    INTERMEDIATE = "intermediate"
    ADVANCED     = "advanced"


# ── /api/upload-resume ────────────────────────────────────────────────────────

class UploadResumeResponse(BaseModel):
    """Returned by POST /api/upload-resume (simple format used by api_routes.py)."""
    text: str


class ResumeTextResponse(BaseModel):
    """Returned by POST /upload-resume (richer format used by routes/upload_resume.py)."""
    resume_text: str
    char_count: int
    experience_level: ExperienceLevel
    detected_skills: List[str] = Field(default_factory=list)
    detected_projects: List[str] = Field(default_factory=list)


# ── /api/generate-questions ───────────────────────────────────────────────────

class GenerateQuestionsRequest(BaseModel):
    """Used by routes/generate_questions.py (primary field)."""
    text: str = ""


class SkillQuestions(BaseModel):
    basic:        List[str] = Field(default_factory=list)
    intermediate: List[str] = Field(default_factory=list)
    advanced:     List[str] = Field(default_factory=list)
    hardest:      List[str] = Field(default_factory=list)


class SkillEntry(BaseModel):
    name:      str
    level:     str           = "intermediate"   # kept for backward-compat; not sent by new prompt
    questions: SkillQuestions = Field(default_factory=SkillQuestions)


class GenerateQuestionsResponse(BaseModel):
    """Exact shape expected by the frontend."""
    skills:           List[SkillEntry] = Field(default_factory=list)
    project_questions: List[str]       = Field(default_factory=list)
    hr_questions:      List[str]       = Field(default_factory=list)


# Alias so llm_client.py can use `ResumeQuestions`
ResumeQuestions = GenerateQuestionsResponse


# ── Generic error ─────────────────────────────────────────────────────────────

class ErrorResponse(BaseModel):
    error: str
