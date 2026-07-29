"""Package runner — allows ``python -m autodev``."""

from __future__ import annotations

import uvicorn

from autodev.core.config import get_settings


def main() -> None:
    """Launch the uvicorn server with settings from the environment."""
    settings = get_settings()
    uvicorn.run(
        "autodev.main:app",
        host=settings.host,
        port=settings.port,
        reload=settings.is_development,
        log_level=settings.log_level.lower(),
    )


if __name__ == "__main__":
    main()
