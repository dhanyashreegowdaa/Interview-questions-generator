"""
Resume parsing service.

Responsibilities:
- Detect file type (PDF / DOCX)
- Extract raw text
- Light post-processing (remove excess whitespace, non-printable chars)
- Heuristic skill / project / experience detection
"""
from __future__ import annotations

import io
import re


from app.models import ExperienceLevel


# ── Constants ────────────────────────────────────────────────────────────────

# Ordered by priority – first match wins per line
_SKILL_KEYWORDS: list[str] = [
    # Languages
    "Python", "Java", "JavaScript", "TypeScript", "C++", "C#", "Go", "Rust",
    "Kotlin", "Swift", "PHP", "Ruby", "Scala", "R", "MATLAB",
    # Frontend
    "React", "Angular", "Vue", "Next.js", "Svelte", "HTML", "CSS", "SASS",
    "Tailwind", "Redux", "GraphQL",
    # Backend
    "FastAPI", "Django", "Flask", "Spring Boot", "Express", "Node.js",
    "NestJS", "Laravel",
    # Data / AI
    "TensorFlow", "PyTorch", "Scikit-learn", "Pandas", "NumPy", "Keras",
    "OpenCV", "Hugging Face", "LangChain", "LlamaIndex",
    # Cloud / DevOps
    "AWS", "Azure", "GCP", "Docker", "Kubernetes", "Terraform", "CI/CD",
    "Jenkins", "GitHub Actions", "Linux",
    # Databases
    "PostgreSQL", "MySQL", "MongoDB", "Redis", "Cassandra", "Elasticsearch",
    "SQLite", "DynamoDB", "Supabase", "Firebase",
    # Mobile
    "Android", "iOS", "Flutter", "React Native",
]

_EXPERIENCE_PATTERNS = {
    ExperienceLevel.EXPERIENCED: re.compile(
        r"(\b[5-9]\s*\+?\s*years?\b|\b1[0-9]\s*\+?\s*years?\b|senior|lead|principal|staff engineer)",
        re.IGNORECASE,
    ),
    ExperienceLevel.INTERMEDIATE: re.compile(
        r"(\b[2-4]\s*\+?\s*years?\b|mid[\-\s]level|associate)",
        re.IGNORECASE,
    ),
}

_PROJECT_SECTION_RE = re.compile(
    r"(projects?|personal projects?|key projects?|notable projects?)",
    re.IGNORECASE,
)


# ── Public Functions ─────────────────────────────────────────────────────────

def extract_text_from_pdf(file_bytes: bytes) -> str:
    """Extract text from a PDF file using pdfplumber."""
    import pdfplumber
    text_parts: list[str] = []
    with pdfplumber.open(io.BytesIO(file_bytes)) as pdf:
        if len(pdf.pages) == 0:
            raise ValueError("The PDF has no pages.")
        for page in pdf.pages:
            page_text = page.extract_text()
            if page_text:
                text_parts.append(page_text)
    return "\n".join(text_parts)


def extract_text_from_docx(file_bytes: bytes) -> str:
    """Extract text from a DOCX file using python-docx."""
    from docx import Document
    doc = Document(io.BytesIO(file_bytes))
    paragraphs = [p.text for p in doc.paragraphs if p.text.strip()]
    return "\n".join(paragraphs)


def clean_text(raw: str) -> str:
    """Remove non-printable characters and normalize whitespace."""
    # Remove non-printable chars (except common whitespace)
    raw = re.sub(r"[^\x20-\x7E\n\t]", " ", raw)
    # Collapse multiple blank lines
    raw = re.sub(r"\n{3,}", "\n\n", raw)
    # Collapse multiple spaces
    raw = re.sub(r" {2,}", " ", raw)
    return raw.strip()


def detect_skills(text: str) -> list[str]:
    """Return a deduplicated list of skills found in the resume text."""
    found: list[str] = []
    seen: set[str] = set()
    for skill in _SKILL_KEYWORDS:
        pattern = re.compile(r"\b" + re.escape(skill) + r"\b", re.IGNORECASE)
        if pattern.search(text) and skill.lower() not in seen:
            found.append(skill)
            seen.add(skill.lower())
    return found


def detect_experience_level(text: str) -> ExperienceLevel:
    """Heuristic: look for year-count phrases or seniority titles."""
    for level, pattern in _EXPERIENCE_PATTERNS.items():
        if pattern.search(text):
            return level
    return ExperienceLevel.FRESHER


def detect_projects(text: str) -> list[str]:
    """
    Extract project names beneath a 'Projects' heading.
    Falls back to bold/capitalized lines as candidates.
    """
    projects: list[str] = []
    lines = text.splitlines()
    in_projects_section = False

    for line in lines:
        stripped = line.strip()
        if not stripped:
            continue

        if _PROJECT_SECTION_RE.match(stripped):
            in_projects_section = True
            continue

        # Stop at next major section heading (usually ALL-CAPS or ends with colon)
        if in_projects_section:
            if re.match(r"^[A-Z][A-Z\s]{4,}:?$", stripped) and stripped != stripped.lower():
                in_projects_section = False
                continue
            # Heuristic: project names are short (< 80 chars) and don't look like bullets
            if 5 < len(stripped) < 80 and not stripped.startswith(("•", "-", "*", "·")):
                projects.append(stripped)
            if len(projects) >= 6:  # cap at 6 to keep context reasonable
                break

    return projects[:6]


def parse_resume(file_bytes: bytes, filename: str) -> dict:
    """
    Full pipeline:
    1. Detect MIME type from filename extension
    2. Extract raw text
    3. Clean
    4. Detect skills / projects / experience
    Returns a dict consumed by the route handler.
    """
    ext = filename.rsplit(".", 1)[-1].lower()

    if ext == "pdf":
        raw = extract_text_from_pdf(file_bytes)
    elif ext in {"docx", "doc"}:
        raw = extract_text_from_docx(file_bytes)
    else:
        raise ValueError(f"Unsupported file type: .{ext}. Only PDF and DOCX are accepted.")

    if not raw.strip():
        raise ValueError("Could not extract any text from the uploaded file. The file may be image-based or corrupted.")

    cleaned = clean_text(raw)
    skills = detect_skills(cleaned)
    experience_level = detect_experience_level(cleaned)
    projects = detect_projects(cleaned)

    return {
        "resume_text": cleaned,
        "char_count": len(cleaned),
        "experience_level": experience_level,
        "detected_skills": skills,
        "detected_projects": projects,
    }
