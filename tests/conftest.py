"""Shared pytest fixtures."""

from __future__ import annotations

from collections.abc import AsyncGenerator

import pytest
from httpx import ASGITransport, AsyncClient

from autodev.app import create_app
from autodev.core.config import Settings


@pytest.fixture
def test_settings() -> Settings:
    """Return a Settings instance tuned for testing."""
    return Settings(
        app_name="AutoDev AI Test",
        app_env="development",
        debug=True,
        log_level="WARNING",
    )


@pytest.fixture
async def client(test_settings: Settings) -> AsyncGenerator[AsyncClient, None]:
    """Yield an async HTTP client wired to a fresh app instance."""
    app = create_app(settings=test_settings)
    transport = ASGITransport(app=app)  # type: ignore[arg-type]
    async with AsyncClient(transport=transport, base_url="http://testserver") as ac:
        yield ac
