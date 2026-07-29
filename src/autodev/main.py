"""Uvicorn entry-point.

Run with:
    uv run python -m autodev
    # or
    uv run uvicorn autodev.main:app --reload
"""

from autodev.app import create_app

app = create_app()
