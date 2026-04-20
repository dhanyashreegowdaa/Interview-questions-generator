#!/usr/bin/env python3
"""
Entrypoint – run directly with:
    python run.py
or with uvicorn:
    uvicorn app.main:app --reload
"""
import uvicorn

if __name__ == "__main__":
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        log_level="info",
    )
