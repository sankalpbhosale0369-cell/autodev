"""Unit tests for the health-check endpoint."""

from __future__ import annotations

import pytest
from httpx import AsyncClient


@pytest.mark.unit
async def test_health_returns_200(client: AsyncClient) -> None:
    """GET /api/v1/health should return 200 with status=healthy."""
    response = await client.get("/api/v1/health")

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert data["version"] == "0.1.0"


@pytest.mark.unit
async def test_health_response_schema(client: AsyncClient) -> None:
    """Response body must contain exactly the expected keys."""
    response = await client.get("/api/v1/health")
    data = response.json()

    assert set(data.keys()) == {"status", "version"}
