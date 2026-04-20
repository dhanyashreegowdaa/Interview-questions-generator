@echo off
REM ─────────────────────────────────────────────────────────────────────────────
REM  start_backend.bat — One-click setup + launch for Windows
REM  Run from the project root: resume-ace-main\
REM ─────────────────────────────────────────────────────────────────────────────

echo.
echo  ╔══════════════════════════════════════════════╗
echo  ║  AI Resume Interview Generator — Backend     ║
echo  ╚══════════════════════════════════════════════╝
echo.

cd backend

REM ── Check / create .env ───────────────────────────────────────────────────
if not exist .env (
    echo [SETUP] .env not found — copying from .env.example ...
    copy .env.example .env
    echo.
    echo  ⚠  ACTION REQUIRED: Open backend\.env and set your OPENAI_API_KEY
    echo  ⚠  Then re-run this script.
    echo.
    pause
    exit /b 1
)

REM ── Create virtual environment if missing ─────────────────────────────────
if not exist venv\Scripts\activate (
    echo [SETUP] Creating virtual environment ...
    python -m venv venv
)

REM ── Activate venv ─────────────────────────────────────────────────────────
call venv\Scripts\activate

REM ── Install dependencies ──────────────────────────────────────────────────
echo [SETUP] Installing dependencies ...
pip install -r requirements.txt --quiet

REM ── Run server ────────────────────────────────────────────────────────────
echo.
echo [START] Launching FastAPI on http://localhost:8000
echo         Swagger UI:  http://localhost:8000/docs
echo.
python run.py
