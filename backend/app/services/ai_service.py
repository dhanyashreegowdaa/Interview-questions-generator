"""
ai_service.py – Generate interview questions using OpenAI (synchronous wrapper).

Used by api_routes.py (the primary active route handler).

Responsibilities:
 - Call OpenAI chat completion synchronously (api_routes is sync)
 - Parse + validate JSON response
 - Return FALLBACK_QUESTIONS on ANY failure — never raises, never 500
 - Limit output to top 5 skills, deduplicate questions
"""
from __future__ import annotations

import json
import logging
import os
import time

logger = logging.getLogger(__name__)

# ── Fallback — always returned when AI is unavailable ─────────────────────────

FALLBACK_QUESTIONS: dict = {
    "skills": [
        {
            "name": "General Engineering",
            "questions": {
                "basic": [
                    "Walk me through a project where you had to learn a new technology quickly. How did you approach it?",
                    "How do you decide between using an existing library versus writing custom code?",
                    "Describe how you would approach debugging a system that fails non-deterministically.",
                    "How do you ensure the code you write is maintainable by others?",
                    "What does 'good enough' mean to you when shipping a feature under deadline pressure?",
                ],
                "intermediate": [
                    "You inherit a codebase with no documentation and failing tests. What's your first week plan?",
                    "Describe a situation where a performance bottleneck was hiding in plain sight. How did you find and fix it?",
                    "How would you design a retry mechanism that avoids thundering-herd problems?",
                    "Walk me through how you would add observability to a service that currently has none.",
                    "How do you handle backward compatibility when changing a public API used by multiple consumers?",
                ],
                "advanced": [
                    "Your service handles 50k RPS and is hitting database connection pool limits. What are your levers?",
                    "Compare the trade-offs between eventual consistency and strong consistency for a distributed counter.",
                    "How would you architect a feature-flag system that supports gradual rollouts and instant rollback?",
                    "Describe the failure modes of a distributed cache and how you would design around each.",
                    "You need to migrate a live database schema with zero downtime. Walk me through the steps.",
                ],
                "hardest": [
                    "Design a globally distributed rate limiter that remains accurate under network partitions and clock drift.",
                    "Your deployment pipeline takes 45 minutes and a hotfix is needed immediately. How do you handle it without compromising safety?",
                    "Describe how you would detect and remediate data inconsistency caused by a partial failure during a distributed transaction.",
                    "How would you build a system that can replay 6 months of events to reconstruct application state after a catastrophic data loss?",
                    "You are given a multi-tenant SaaS system where one tenant's query is degrading performance for all others. Design a solution that isolates noisy tenants without a full rewrite.",
                ],
            },
        }
    ],
    "project_questions": [
        "What was the hardest technical decision you made in this project and what alternatives did you consider?",
        "If this project had to support 100x its current load, what would break first and how would you fix it?",
        "Describe a bug that took the longest to find. What made it hard to reproduce?",
        "How did you validate that your architecture was the right choice before committing to it?",
        "What would you redesign if you started this project today with your current knowledge?",
        "How did you handle error propagation between the different layers of your system?",
        "What security vulnerabilities did you consider and how did you mitigate them?",
        "How would you add end-to-end tracing and alerting to this project with minimal code changes?",
    ],
    "hr_questions": [
        "Tell me about a time you disagreed with a technical decision made by your team. How did you handle it?",
        "Describe a situation where you had to deliver a feature with incomplete requirements. What did you do?",
        "Tell me about a time you proactively identified and fixed a problem before it became critical.",
        "How have you handled a situation where a deadline was impossible with the current team size or resources?",
        "Describe a time you had to give difficult feedback to a teammate. What was the outcome?",
        "Tell me about a project that didn't go as planned. What did you learn from it?",
    ],
}


# ── JSON helpers ──────────────────────────────────────────────────────────────

def _parse_json(raw: str) -> dict:
    """
    Parse JSON from LLM response, stripping markdown fences if present.
    Returns parsed dict or raises json.JSONDecodeError.
    """
    raw = raw.strip()

    # Strip ``` or ```json fences
    if raw.startswith("```"):
        lines = raw.splitlines()
        inner = lines[1:-1] if lines and lines[-1].strip() == "```" else lines[1:]
        raw = "\n".join(inner).strip()

    # If still not starting with {, find the outermost JSON object
    if not raw.startswith("{"):
        start = raw.find("{")
        end   = raw.rfind("}")
        if start != -1 and end != -1:
            raw = raw[start : end + 1]

    return json.loads(raw)


def _deduplicate_questions(questions: list[str]) -> list[str]:
    """Remove exact duplicates while preserving order."""
    seen: set[str] = set()
    out: list[str] = []
    for q in questions:
        q = q.strip()
        if q and q not in seen:
            seen.add(q)
            out.append(q)
    return out


def _coerce_to_response(raw: dict) -> dict:
    """
    Coerce the raw LLM dict into the exact shape the frontend expects.
    - Limits to top 5 skills
    - Deduplicates questions within each tier
    - Guarantees all required keys are present
    """
    skills_raw = raw.get("skills", [])
    if not isinstance(skills_raw, list):
        skills_raw = []

    # Cap at 5 skills
    skills_raw = skills_raw[:5]

    skills_out = []
    for s in skills_raw:
        if not isinstance(s, dict):
            continue
        q = s.get("questions", {}) if isinstance(s.get("questions"), dict) else {}
        skills_out.append({
            "name":  s.get("name", "Unknown"),
            "level": s.get("level", "intermediate"),
            "questions": {
                "basic":        _deduplicate_questions(q.get("basic",        [])),
                "intermediate": _deduplicate_questions(q.get("intermediate", [])),
                "advanced":     _deduplicate_questions(q.get("advanced",     [])),
                "hardest":      _deduplicate_questions(q.get("hardest",      [])),
            },
        })

    return {
        "skills":           skills_out,
        "project_questions": _deduplicate_questions(raw.get("project_questions", [])),
        "hr_questions":      _deduplicate_questions(raw.get("hr_questions",      [])),
    }


# ── Internal prompt builder ──────────────────────────────────────────────────

_SYSTEM_PROMPT = """\
You are a senior interviewer from Google, Amazon, and Microsoft.
Generate HIGH-QUALITY, RESUME-SPECIFIC interview questions.

RULES:
1. Generate questions for exactly 5 most relevant skills from the resume.
2. NEVER ask generic questions (❌ "What is Python?" ❌ "Explain React").
3. Every question must reference the candidate's actual context.
4. Difficulty must strictly increase: basic < intermediate < advanced < hardest.

OUTPUT — return ONLY valid JSON, no markdown fences, no explanation:
{
  "skills": [
    {
      "name": "<exact skill name>",
      "questions": {
        "basic":        ["q1","q2","q3","q4","q5"],
        "intermediate": ["q1","q2","q3","q4","q5"],
        "advanced":     ["q1","q2","q3","q4","q5"],
        "hardest":      ["q1","q2","q3","q4","q5"]
      }
    }
  ],
  "project_questions": ["q1","q2","q3","q4","q5","q6","q7","q8"],
  "hr_questions":      ["q1","q2","q3","q4","q5","q6"]
}"""


def _build_user_prompt(resume_text: str) -> str:
    truncated = resume_text[:12_000]
    if len(resume_text) > 12_000:
        truncated += "\n\n[... resume truncated ...]"
    return f"""\
Here is the candidate's resume:

==============================
{truncated}
==============================

Instructions:
1. Pick the top 5 most relevant skills from this resume.
2. For EACH skill generate EXACTLY: 5 basic, 5 intermediate, 5 advanced, 5 hardest questions.
3. Generate EXACTLY 8 project-specific deep-dive questions referencing actual projects.
4. Generate EXACTLY 6 behavioral/HR questions — scenario-based, NO generic questions.
5. Ensure no question is repeated across tiers or skills.
6. Return ONLY the JSON object — no extra text before or after."""


# ── Main synchronous entry point ─────────────────────────────────────────────

def generate_questions(resume_text: str) -> dict:
    """
    Generate interview questions from resume text synchronously.

    Tries OpenAI (up to 3 attempts). Falls back to FALLBACK_QUESTIONS on
    any failure so the application NEVER returns a 500 error.

    Returns:
        dict with keys: skills, project_questions, hr_questions
    """
    api_key = os.getenv("OPENAI_API_KEY", "").strip()

    # No valid key → skip AI entirely
    if not api_key or api_key.startswith("sk-...") or api_key.startswith("your_key"):
        logger.warning("No valid OPENAI_API_KEY found. Returning fallback questions.")
        print("INFO: No valid OPENAI_API_KEY found. Returning fallback questions.")
        return FALLBACK_QUESTIONS

    try:
        from openai import OpenAI, AuthenticationError, RateLimitError, APIError
    except ImportError:
        logger.error("openai package not installed. Returning fallback questions.")
        return FALLBACK_QUESTIONS

    client = OpenAI(api_key=api_key)
    model  = os.getenv("OPENAI_MODEL", "gpt-4o-mini")

    json_mode_models = {"gpt-4o", "gpt-4o-mini", "gpt-4-turbo", "gpt-4-turbo-preview"}
    use_json_mode    = any(model.startswith(m) for m in json_mode_models)

    kwargs: dict = {
        "model": model,
        "messages": [
            {"role": "system", "content": _SYSTEM_PROMPT},
            {"role": "user",   "content": _build_user_prompt(resume_text)},
        ],
        "temperature": 0.7,
        "max_tokens":  8192,
    }
    if use_json_mode:
        kwargs["response_format"] = {"type": "json_object"}

    print(f"INFO: Calling OpenAI model={model} | json_mode={use_json_mode}")

    raw_content: str = ""
    last_error:  Exception | None = None

    for attempt in range(1, 4):       # up to 3 attempts
        try:
            response    = client.chat.completions.create(**kwargs)
            raw_content = response.choices[0].message.content or ""
            print(f"INFO: AI response received ({len(raw_content)} chars) on attempt {attempt}")
            break

        except AuthenticationError as e:
            print(f"ERROR: OpenAI authentication failed: {e}")
            logger.error("OpenAI authentication failed: %s", e)
            return FALLBACK_QUESTIONS

        except RateLimitError as e:
            print(f"ERROR: OpenAI rate limit hit (attempt {attempt}): {e}")
            logger.warning("OpenAI rate limit (attempt %d): %s", attempt, e)
            last_error = e
            if attempt < 3:
                time.sleep(3)

        except APIError as e:
            print(f"ERROR: OpenAI API error (attempt {attempt}): {e}")
            logger.warning("OpenAI API error (attempt %d): %s", attempt, e)
            last_error = e
            if attempt < 3:
                time.sleep(2)

        except Exception as e:
            print(f"ERROR: Unexpected error calling OpenAI (attempt {attempt}): {e}")
            logger.exception("Unexpected OpenAI error (attempt %d): %s", attempt, e)
            last_error = e
            if attempt < 3:
                time.sleep(1)
    else:
        # All 3 attempts failed
        print(f"ERROR: All 3 OpenAI attempts failed. Last error: {last_error}. Using fallback.")
        return FALLBACK_QUESTIONS

    # Attempt JSON parse
    print(f"INFO: AI RAW RESPONSE (first 300 chars): {raw_content[:300]}")
    try:
        parsed = _parse_json(raw_content)
    except Exception as parse_err:
        print(f"ERROR: Failed to parse LLM JSON: {parse_err}. Using fallback.")
        logger.warning("JSON parse failed: %s | raw: %s", parse_err, raw_content[:500])
        return FALLBACK_QUESTIONS

    # Coerce + clean
    try:
        result = _coerce_to_response(parsed)
    except Exception as coerce_err:
        print(f"ERROR: Failed to coerce LLM output: {coerce_err}. Using fallback.")
        logger.warning("Coercion failed: %s", coerce_err)
        return FALLBACK_QUESTIONS

    # Sanity check: must have at least some data
    if not result.get("skills") and not result.get("project_questions"):
        print("WARN: LLM returned empty data. Using fallback.")
        return FALLBACK_QUESTIONS

    return result
