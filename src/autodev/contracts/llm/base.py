"""LLM provider contract — protocol for language model integrations.

Every LLM provider (Gemini, OpenAI, Anthropic, local models) implements
this protocol.  Agent code and service code interact **only** through
this interface — they never import provider-specific libraries.

Design decisions
----------------
- ``generate()`` is **async** because LLM calls are I/O-bound network
  requests and should not block the event loop.
- ``generate()`` accepts a list of messages (not a raw string) to support
  multi-turn conversations and system/user prompt separation.  Each message
  is a dict with ``"role"`` and ``"content"`` keys.
- ``health_check()`` is **async** — it may hit the provider's API to verify
  connectivity and key validity.
- Returns ``LLMResponse`` (not raw strings) so every caller gets metadata
  (latency, tokens, model name) without additional plumbing.

References
----------
- ARCHITECTURE.md §5.2 — BaseLLMProvider protocol
- ARCHITECTURE.md §5.4 — Infrastructure implements domain ports
- ARCHITECTURE.md DD-05 — Gemini first, provider-agnostic interface
- PRD FR-037-FR-042 — LLM integration requirements
"""

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable

from autodev.contracts.models import LLMResponse


@runtime_checkable
class LLMProvider(Protocol):
    """Protocol that every LLM provider must satisfy.

    Implementations live in ``infrastructure/`` and are injected into
    agents via dependency injection.  Agent code never depends on
    concrete provider classes.

    Examples
    --------
    A minimal mock implementation (for testing)::

        class MockLLMProvider:
            model_name = "mock-model"

            async def generate(
                self,
                messages: list[dict[str, str]],
                **kwargs: Any,
            ) -> LLMResponse:
                return LLMResponse(
                    content="Mock response",
                    model=self.model_name,
                )

            async def health_check(self) -> bool:
                return True
    """

    @property
    def model_name(self) -> str:
        """The identifier of the model this provider is configured to use.

        Examples: ``"gemini-2.0-flash"``, ``"gpt-4o"``, ``"claude-sonnet-4"``.
        """
        ...

    async def generate(
        self,
        messages: list[dict[str, str]],
        **kwargs: Any,
    ) -> LLMResponse:
        """Send a prompt to the LLM and return a structured response.

        Parameters
        ----------
        messages:
            A list of message dictionaries, each with ``"role"`` and
            ``"content"`` keys.  Roles are typically ``"system"``,
            ``"user"``, and ``"assistant"``.

            Example::

                [
                    {"role": "system", "content": "You are a planner..."},
                    {"role": "user", "content": "Build a todo app"},
                ]

        **kwargs:
            Provider-specific options (e.g., ``temperature``,
            ``max_tokens``, ``response_format``).  Protocols cannot
            enumerate these because they vary by provider.

        Returns
        -------
        LLMResponse
            A structured response including content, model name,
            token counts (if available), and latency.

        Raises
        ------
        LLMProviderError
            If the provider fails after exhausting retries (network
            error, rate limit, invalid API key, etc.).

        Notes
        -----
        Implementations should:

        1. Measure latency and populate ``LLMResponse.latency_ms``.
        2. Populate token counts if the provider reports them.
        3. Implement retry with exponential backoff for transient
           errors (PRD FR-041).
        4. Log every call for observability (PRD FR-042).

        References
        ----------
        - PRD FR-037, FR-038, FR-041, FR-042
        """
        ...

    async def health_check(self) -> bool:
        """Verify that the provider is reachable and the API key is valid.

        Returns
        -------
        bool
            ``True`` if the provider is healthy and ready to serve
            requests.  ``False`` otherwise.

        Notes
        -----
        This method should **not raise exceptions**.  It returns ``False``
        on any error (network timeout, invalid key, etc.).

        Implementations may use a lightweight API call (e.g., list
        available models) to verify connectivity.
        """
        ...
