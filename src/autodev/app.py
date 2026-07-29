"""FastAPI application factory.

Follows the *factory pattern* so that multiple app instances can be created
for testing with different configurations without module-level side effects.
"""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from autodev.core.config import Settings, get_settings
from autodev.core.logging import setup_logging

logger = logging.getLogger(__name__)


def create_app(settings: Settings | None = None) -> FastAPI:
    """Build and return a fully-configured FastAPI application.

    Parameters
    ----------
    settings:
        Optional override — primarily used in tests.  Falls back to the
        global singleton produced by ``get_settings()``.
    """
    settings = settings or get_settings()

    setup_logging(level=settings.log_level)

    # ── Lifecycle ────────────────────────────────────────────────────────
    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        logger.info("🚀 %s starting (env=%s)", settings.app_name, settings.app_env)
        yield
        logger.info("👋 %s shutting down", settings.app_name)

    app = FastAPI(
        title=settings.app_name,
        version="0.1.0",
        docs_url="/docs" if settings.is_development else None,
        redoc_url="/redoc" if settings.is_development else None,
        debug=settings.debug,
        lifespan=lifespan,
    )

    # ── Middleware ────────────────────────────────────────────────────────
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # ── Routers ──────────────────────────────────────────────────────────
    from autodev.api.v1.router import api_router

    app.include_router(api_router, prefix="/api/v1")

    return app
