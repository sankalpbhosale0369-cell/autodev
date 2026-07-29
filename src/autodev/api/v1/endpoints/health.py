"""Health-check endpoints.

Provides a lightweight ``/health`` route used by orchestrators (Docker,
Kubernetes, load balancers) to determine service readiness.
"""

from __future__ import annotations

from fastapi import APIRouter

from autodev.api.v1.schemas.health import HealthResponse

router = APIRouter()


@router.get("/health", response_model=HealthResponse)
async def health_check() -> HealthResponse:
    """Return basic service health information."""
    return HealthResponse(status="healthy", version="0.1.0")
