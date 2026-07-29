"""Application-wide exceptions.

Base exception classes that can be used across all layers.
Domain-specific exceptions should subclass these bases.
"""

from __future__ import annotations


class AutoDevError(Exception):
    """Root exception for all AutoDev AI errors.

    Every custom exception in the project inherits from this class,
    enabling a single ``except AutoDevError`` to catch any
    application-level error.
    """


# -- LLM Provider Exceptions -------------------------------------------------


class LLMProviderError(AutoDevError):
    """Base exception for all LLM provider errors.

    Raised when an LLM provider fails to produce a response after
    exhausting retries.  Concrete providers should raise subclasses
    of this exception.

    Attributes
    ----------
    provider:
        Name of the provider that raised the error (e.g., ``"gemini"``).
    model:
        Model identifier that was in use when the error occurred.
    """

    def __init__(
        self,
        message: str,
        *,
        provider: str = "",
        model: str = "",
    ) -> None:
        self.provider = provider
        self.model = model
        super().__init__(message)


class LLMAuthenticationError(LLMProviderError):
    """Raised when the LLM API key is invalid or missing."""


class LLMRateLimitError(LLMProviderError):
    """Raised when the LLM provider returns a rate-limit error."""


class LLMResponseError(LLMProviderError):
    """Raised when the LLM response cannot be parsed or is empty."""


# -- Plan Exceptions ----------------------------------------------------------


class PlanGenerationError(AutoDevError):
    """Raised when the planner fails to produce a valid execution plan."""
