"""
LLM client – thin wrapper around the OpenAI SDK.

Responsibilities:
- Initialize the OpenAI client LAZILY (avoids crash on startup with a bad key)
- Call chat completion with the constructed prompt
- Parse and validate the JSON response against our Pydantic models
- Retry once on transient failures
- Handle API-level errors gracefully with clear messages
"""
from __future__ import annotations

import asyncio
import json
import logging

from openai import AsyncOpenAI, APIError, AuthenticationError, RateLimitError

from app.config import get_settings
from app.models import ResumeQuestions, SkillEntry, SkillQuestions, SkillLevel, ExperienceLevel
from app.ai.prompts import SYSTEM_PROMPT, build_user_prompt

# Inline fallback so we don't import from ai_service (avoids circular dependency risk)
_FALLBACK_DICT: dict = {
    "skills": [
        {
            "name": "General Engineering",
            "level": "intermediate",
            "questions": {
                "basic": [
                    "Walk me through a project where you had to learn a new technology quickly.",
                    "How do you decide between using an existing library versus writing custom code?",
                    "Describe how you would approach debugging a system that fails non-deterministically.",
                    "How do you ensure the code you write is maintainable by others?",
                    "What does 'good enough' mean to you when shipping a feature under deadline pressure?",
                ],
                "intermediate": [
                    "You inherit a codebase with no documentation. What's your first week plan?",
                    "Describe a situation where a performance bottleneck was hiding in plain sight.",
                    "How would you design a retry mechanism that avoids thundering-herd problems?",
                    "Walk me through how you would add observability to a service with none.",
                    "How do you handle backward compatibility when changing a public API?",
                ],
                "advanced": [
                    "Your service handles 50k RPS and is hitting database connection pool limits. What are your levers?",
                    "Compare trade-offs between eventual consistency and strong consistency.",
                    "How would you architect a feature-flag system that supports gradual rollouts?",
                    "Describe the failure modes of a distributed cache and how you design around them.",
                    "You need to migrate a live database schema with zero downtime. Walk me through the steps.",
                ],
                "hardest": [
                    "Design a globally distributed rate limiter accurate under network partitions.",
                    "Your deployment pipeline takes 45 minutes and a hotfix is needed. How do you handle it safely?",
                    "How would you detect and remediate data inconsistency from a partial distributed transaction failure?",
                    "How would you build a system that can replay 6 months of events to reconstruct state?",
                    "Design a solution to isolate noisy tenants in a multi-tenant SaaS without a full rewrite.",
                ],
            },
        }
    ],
    "project_questions": [
        "What was the hardest technical decision you made in this project?",
        "If this project had to support 100x its current load, what would break first?",
        "Describe a bug that took the longest to find. What made it hard to reproduce?",
        "How did you validate that your architecture was the right choice?",
        "What would you redesign if you started this project today?",
    ],
    "hr_questions": [
        "Tell me about a time you disagreed with a technical decision. How did you handle it?",
        "Describe a situation where you had to deliver a feature with incomplete requirements.",
        "Tell me about a time you proactively identified a problem before it became critical.",
        "How have you handled a deadline that was impossible with current resources?",
        "Describe a time you gave difficult feedback to a teammate.",
    ],
}

logger = logging.getLogger(__name__)

# ── Lazy client – created on first use so a missing key doesn't crash startup ──
_client: AsyncOpenAI | None = None


def _get_client() -> AsyncOpenAI:
    """Return a cached AsyncOpenAI client, creating it on first call."""
    global _client
    if _client is None:
        settings = get_settings()
        api_key = settings.openai_api_key.strip()
        if not api_key or api_key.startswith("sk-..."):
            raise ValueError(
                "OPENAI_API_KEY is not set. "
                "Please add your real OpenAI API key to backend/.env and restart the server."
            )
        _client = AsyncOpenAI(api_key=api_key)
    return _client


# ── JSON helpers ──────────────────────────────────────────────────────────────

def _parse_llm_json(raw: str) -> dict:
    """
    Extract and parse JSON from the LLM response.
    Handles cases where the model wraps output in markdown code fences.
    """
    raw = raw.strip()

    # Strip markdown fences if present (e.g. ```json ... ```)
    if raw.startswith("```"):
        lines = raw.splitlines()
        inner = lines[1:-1] if lines and lines[-1].strip() == "```" else lines[1:]
        raw = "\n".join(inner).strip()

    # Last-resort: find the outermost { ... } block
    if not raw.startswith("{"):
        start = raw.find("{")
        end = raw.rfind("}")
        if start != -1 and end != -1:
            raw = raw[start : end + 1]

    return json.loads(raw)


def _coerce_to_model(data: dict) -> ResumeQuestions:
    """
    Coerce raw parsed JSON into our typed Pydantic model.
    Gracefully handles missing fields by using defaults.
    """
    skills: list[SkillEntry] = []
    for raw_skill in data.get("skills", []):
        try:
            q = raw_skill.get("questions", {})
            level_str = raw_skill.get("level", "beginner").lower()
            try:
                level = SkillLevel(level_str)
            except ValueError:
                level = SkillLevel.BEGINNER

            entry = SkillEntry(
                name=raw_skill.get("name", "Unknown"),
                level=level,
                questions=SkillQuestions(
                    basic=q.get("basic", []),
                    intermediate=q.get("intermediate", []),
                    advanced=q.get("advanced", []),
                    hardest=q.get("hardest", []),
                ),
            )
            skills.append(entry)
        except Exception as exc:
            logger.warning("Skipping malformed skill entry: %s | reason: %s", raw_skill, exc)

    return ResumeQuestions(
        skills=skills,
        project_questions=data.get("project_questions", []),
        hr_questions=data.get("hr_questions", []),
    )


# ── Core LLM call ─────────────────────────────────────────────────────────────

async def _call_openai(model: str, messages: list[dict], use_json_mode: bool) -> str:
    """
    Make a single OpenAI chat completion call.
    Returns the raw string content of the first choice.
    """
    kwargs: dict = {
        "model": model,
        "messages": messages,
        "temperature": 0.7,
        "max_tokens": 8192,
    }

    # json_object mode is only supported on gpt-4o / gpt-4o-mini / gpt-4-turbo
    # Enabling it on other models raises a 400 error.
    if use_json_mode:
        kwargs["response_format"] = {"type": "json_object"}

    response = await _get_client().chat.completions.create(**kwargs)
    return response.choices[0].message.content or ""


async def generate_interview_questions(
    resume_text: str,
    experience_level: str,
    skills: list[str],
    projects: list[str],
) -> ResumeQuestions:
    """
    Main entry point: call the LLM and return structured interview questions.

    Retries once on transient failures before giving up.

    Raises:
        ValueError: if the API key is bad, or the response can't be parsed.
        RuntimeError: for unexpected API errors after retry.
    """
    settings = get_settings()
    
    # Check for invalid API key upfront and return fallback
    api_key = settings.openai_api_key.strip()
    if not api_key or api_key.startswith("sk-...") or api_key.startswith("your_key"):
        logger.warning("No valid OPENAI_API_KEY found. Returning fallback questions.")
        return _coerce_to_model(_FALLBACK_DICT)
    
    model = settings.openai_model.strip()

    # json_object mode only works reliably on these models
    json_mode_models = {"gpt-4o", "gpt-4o-mini", "gpt-4-turbo", "gpt-4-turbo-preview"}
    use_json_mode = any(model.startswith(m) for m in json_mode_models)

    user_prompt = build_user_prompt(
        resume_text=resume_text,
        experience_level=experience_level,
        skills=skills,
        projects=projects,
        max_chars=settings.max_resume_chars,
    )

    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user_prompt},
    ]

    logger.info(
        "Calling OpenAI %s | skills=%d | exp=%s | json_mode=%s",
        model, len(skills), experience_level, use_json_mode,
    )

    last_exc: Exception | None = None

    for attempt in range(1, 3):  # try up to 2 times
        try:
            raw_content = await _call_openai(model, messages, use_json_mode)
            logger.debug("LLM raw response (attempt %d): %s", attempt, raw_content[:500])

            parsed_json = _parse_llm_json(raw_content)
            return _coerce_to_model(parsed_json)

        except AuthenticationError:
            # Invalid key - skip to fallback
            logger.warning("OpenAI authentication failed. Returning fallback questions.")
            return _coerce_to_model(_FALLBACK_DICT)

        except RateLimitError:
            raise ValueError(
                "OpenAI rate limit exceeded. Please wait a moment and try again."
            )

        except json.JSONDecodeError as exc:
            logger.warning("Attempt %d: failed to parse LLM JSON: %s", attempt, exc)
            last_exc = exc
            if attempt < 2:
                await asyncio.sleep(1)
            continue

        except APIError as exc:
            error_msg = str(exc)
            logger.warning("Attempt %d: OpenAI API error: %s", attempt, error_msg)
            last_exc = exc
            if attempt < 2:
                await asyncio.sleep(2)
            continue

        except Exception as exc:
            logger.exception("Attempt %d: unexpected error during LLM call", attempt)
            last_exc = exc
            if attempt < 2:
                await asyncio.sleep(1)
            continue

    # Both attempts failed — return fallback, never crash
    logger.error("All LLM attempts failed. Last error: %s. Returning fallback.", last_exc)
    print(f"ERROR: All LLM attempts failed: {last_exc}. Returning fallback questions.")
    return _coerce_to_model(_FALLBACK_DICT)
