"""Unit tests for configuration loading."""

from __future__ import annotations

import pytest

from autodev.core.config import Settings


@pytest.mark.unit
def test_default_settings() -> None:
    """Settings should have sensible defaults without any env vars."""
    settings = Settings()

    assert settings.app_name == "AutoDev AI"
    assert settings.app_env == "development"
    assert settings.debug is True
    assert settings.port == 8000


@pytest.mark.unit
def test_is_production_flag() -> None:
    """is_production should be True only when app_env is 'production'."""
    prod = Settings(app_env="production")
    dev = Settings(app_env="development")

    assert prod.is_production is True
    assert dev.is_production is False


@pytest.mark.unit
def test_is_development_flag() -> None:
    """is_development should be True only when app_env is 'development'."""
    dev = Settings(app_env="development")
    staging = Settings(app_env="staging")

    assert dev.is_development is True
    assert staging.is_development is False
