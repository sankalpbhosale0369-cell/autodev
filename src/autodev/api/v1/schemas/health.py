"""Health-check response schema."""

from __future__ import annotations

from pydantic import BaseModel


class HealthResponse(BaseModel):
    """Schema for the ``GET /health`` response."""

    status: str
    version: str
