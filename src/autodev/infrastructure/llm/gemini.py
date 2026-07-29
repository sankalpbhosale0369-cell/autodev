"""Google Gemini LLM provider -- concrete implementation of LLMProvider.

This module adapts the Google GenAI SDK (``google-genai``) to the
``LLMProvider`` protocol defined in ``contracts/llm/base.py``.  It is
the **only** place in the codebase that imports ``google.genai``.

Responsibilities
----------------
- Read API key from configuration (never hardcoded).
- Convert the GenAI SDK response into the project's ``LLMResponse`` model.
- Map SDK exceptions into project-specific exceptions.
- Measure latency and populate token usage metadata.
- Provide a ``health_check()`` that verifies API connectivity.

Design
------
- The Planner and other agents depend on the ``LLMProvider`` protocol,
  never on this concrete class.  This module lives in ``infrastructure/``
  because it adapts an external service (ARCHITECTURE.md SS5.4).
- Configuration is injected via constructor parameters (API key, model
  name, generation config).  The caller is responsible for reading
  ``Settings`` and passing values in.

References
----------
- ARCHITECTURE.md DD-05 -- Gemini first, provider-agnostic interface
- PRD FR-037-FR-042 -- LLM integration requirements
"""

from __future__ import annotations

import logging
import time
from typing import Any

from google import genai
from google.genai import types

from autodev.contracts.models import LLMResponse
from autodev.core.exceptions import (
    LLMAuthenticationError,
    LLMProviderError,
    LLMRateLimitError,
    LLMResponseError,
)

logger = logging.getLogger(__name__)

# Provider identifier used in exceptions and logs.
_PROVIDER_NAME = "gemini"


class GeminiClient:
    """Concrete LLM provider that wraps the Google GenAI SDK.

    Satisfies the ``LLMProvider`` protocol via structural typing --
    no inheritance required.

    Parameters
    ----------
    api_key:
        Google AI API key.  Must be a non-empty string.
    model:
        Gemini model identifier (e.g., ``"gemini-2.0-flash"``).
    temperature:
        Sampling temperature (0.0-2.0).  Lower = more deterministic.
    max_output_tokens:
        Maximum number of tokens in the response.

    Raises
    ------
    LLMAuthenticationError
        If ``api_key`` is empty or None.

    Examples
    --------
    ::

        client = GeminiClient(
            api_key="your-api-key",
            model="gemini-2.0-flash",
        )
        response = await client.generate([
            {"role": "user", "content": "Hello!"},
        ])
    """

    def __init__(
        self,
        api_key: str,
        *,
        model: str = "gemini-2.0-flash",
        temperature: float = 0.7,
        max_output_tokens: int = 8192,
    ) -> None:
        if not api_key:
            raise LLMAuthenticationError(
                "Gemini API key must be a non-empty string.",
                provider=_PROVIDER_NAME,
                model=model,
            )

        self._api_key = api_key
        self._model = model
        self._temperature = temperature
        self._max_output_tokens = max_output_tokens

        # Create the GenAI client with the API key.
        self._client = genai.Client(api_key=self._api_key)

        logger.info(
            "GeminiClient initialised (model=%s, temperature=%.1f, max_tokens=%d)",
            self._model,
            self._temperature,
            self._max_output_tokens,
        )

    # -- LLMProvider protocol properties --------------------------------------

    @property
    def model_name(self) -> str:
        """Return the configured Gemini model identifier."""
        return self._model

    # -- LLMProvider protocol methods -----------------------------------------

    async def generate(
        self,
        messages: list[dict[str, str]],
        **kwargs: Any,
    ) -> LLMResponse:
        """Send messages to Gemini and return a structured response.

        Converts the standard message format (role/content dicts) into
        the GenAI SDK's expected format, calls the API, and wraps the
        result in an ``LLMResponse``.

        Parameters
        ----------
        messages:
            List of message dicts with ``"role"`` and ``"content"`` keys.
        **kwargs:
            Additional generation parameters (override instance defaults).

        Returns
        -------
        LLMResponse
            Structured response with content, token counts, and latency.

        Raises
        ------
        LLMAuthenticationError
            If the API key is invalid.
        LLMRateLimitError
            If the API returns a rate-limit (429) error.
        LLMResponseError
            If the response is empty or cannot be parsed.
        LLMProviderError
            For all other API errors.

        References
        ----------
        - PRD FR-037, FR-041, FR-042
        """
        # Build the content parts and extract system instruction.
        contents, system_instruction = self._build_contents(messages)

        # Build the generation config.
        config = types.GenerateContentConfig(
            temperature=kwargs.get("temperature", self._temperature),
            max_output_tokens=kwargs.get("max_output_tokens", self._max_output_tokens),
            system_instruction=system_instruction,
        )

        logger.debug(
            "Gemini generate: model=%s, messages=%d",
            self._model,
            len(messages),
        )

        start_time = time.perf_counter()

        try:
            response = await self._client.aio.models.generate_content(
                model=self._model,
                contents=contents,
                config=config,
            )
        except Exception as exc:
            self._handle_exception(exc)

        elapsed_ms = (time.perf_counter() - start_time) * 1000

        # Extract the text content from the response.
        content = self._extract_text(response)

        # Extract token usage if available.
        prompt_tokens, completion_tokens = self._extract_token_usage(response)

        logger.info(
            "Gemini response: model=%s, latency=%.1fms, prompt_tokens=%s, "
            "completion_tokens=%s, content_length=%d",
            self._model,
            elapsed_ms,
            prompt_tokens,
            completion_tokens,
            len(content),
        )

        return LLMResponse(
            content=content,
            model=self._model,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            latency_ms=elapsed_ms,
        )

    async def health_check(self) -> bool:
        """Verify Gemini API connectivity.

        Sends a minimal prompt to confirm the API key is valid and
        the model is reachable.

        Returns
        -------
        bool
            ``True`` if the API responds successfully, ``False`` otherwise.

        Notes
        -----
        This method **never raises exceptions**.  All errors are caught
        and result in a ``False`` return value.
        """
        try:
            response = await self._client.aio.models.generate_content(
                model=self._model,
                contents="ping",
            )
            return response is not None
        except Exception:
            logger.warning(
                "Gemini health check failed (model=%s)",
                self._model,
                exc_info=True,
            )
            return False

    # -- Private helpers ------------------------------------------------------

    @staticmethod
    def _build_contents(
        messages: list[dict[str, str]],
    ) -> tuple[list[dict[str, Any]], str | None]:
        """Convert standard message format to GenAI SDK format.

        The new GenAI SDK supports system instructions natively via
        ``GenerateContentConfig.system_instruction``.

        Parameters
        ----------
        messages:
            Standard role/content message dicts.

        Returns
        -------
        tuple[list[dict[str, Any]], str | None]
            A tuple of (contents, system_instruction).
            ``system_instruction`` is ``None`` if no system messages exist.
        """
        contents: list[dict[str, Any]] = []
        system_parts: list[str] = []

        for msg in messages:
            role = msg.get("role", "user")
            content = msg.get("content", "")

            if role == "system":
                system_parts.append(content)
            elif role == "assistant":
                contents.append({"role": "model", "parts": [{"text": content}]})
            else:
                contents.append({"role": "user", "parts": [{"text": content}]})

        system_instruction = "\n\n".join(system_parts) if system_parts else None

        return contents, system_instruction

    def _extract_text(self, response: Any) -> str:
        """Extract the text content from a GenAI SDK response.

        Parameters
        ----------
        response:
            The raw GenAI SDK response object.

        Returns
        -------
        str
            The text content of the response.

        Raises
        ------
        LLMResponseError
            If the response has no text content.
        """
        try:
            text = response.text
            if not text:
                raise LLMResponseError(
                    "Gemini returned an empty response.",
                    provider=_PROVIDER_NAME,
                    model=self._model,
                )
            return text
        except (ValueError, AttributeError) as exc:
            raise LLMResponseError(
                f"Failed to extract text from Gemini response: {exc}",
                provider=_PROVIDER_NAME,
                model=self._model,
            ) from exc

    @staticmethod
    def _extract_token_usage(response: Any) -> tuple[int | None, int | None]:
        """Extract token usage from a GenAI SDK response.

        Parameters
        ----------
        response:
            The raw GenAI SDK response object.

        Returns
        -------
        tuple[int | None, int | None]
            ``(prompt_tokens, completion_tokens)``.
        """
        try:
            usage = response.usage_metadata
            prompt_tokens = getattr(usage, "prompt_token_count", None)
            completion_tokens = getattr(usage, "candidates_token_count", None)
            return prompt_tokens, completion_tokens
        except (AttributeError, TypeError):
            return None, None

    def _handle_exception(self, exc: Exception) -> None:
        """Map SDK exceptions to project-specific exceptions.

        Parameters
        ----------
        exc:
            The exception raised by the GenAI SDK.

        Raises
        ------
        LLMAuthenticationError
            For permission/authentication errors.
        LLMRateLimitError
            For rate-limit errors.
        LLMProviderError
            For all other errors.
        """
        exc_str = str(exc).lower()

        # Check for authentication errors.
        if "permission" in exc_str or "403" in exc_str or "api key" in exc_str:
            raise LLMAuthenticationError(
                f"Gemini authentication failed: {exc}",
                provider=_PROVIDER_NAME,
                model=self._model,
            ) from exc

        # Check for rate-limit errors.
        if "429" in exc_str or "resource" in exc_str or "rate" in exc_str:
            raise LLMRateLimitError(
                f"Gemini rate limit exceeded: {exc}",
                provider=_PROVIDER_NAME,
                model=self._model,
            ) from exc

        # All other errors.
        raise LLMProviderError(
            f"Gemini API error: {exc}",
            provider=_PROVIDER_NAME,
            model=self._model,
        ) from exc
