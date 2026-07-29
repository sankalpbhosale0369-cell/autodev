"""Tests for GeminiClient -- protocol compliance, mocking, exception mapping."""

from __future__ import annotations

from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from autodev.contracts.llm.base import LLMProvider
from autodev.contracts.models import LLMResponse
from autodev.core.exceptions import (
    LLMAuthenticationError,
    LLMProviderError,
    LLMRateLimitError,
    LLMResponseError,
)
from autodev.infrastructure.llm.gemini import GeminiClient

# -- Helpers ------------------------------------------------------------------


def _make_mock_response(
    text: str = "Hello from Gemini",
    prompt_tokens: int = 10,
    completion_tokens: int = 20,
) -> MagicMock:
    """Create a mock GenAI SDK response."""
    response = MagicMock()
    response.text = text
    response.usage_metadata = MagicMock()
    response.usage_metadata.prompt_token_count = prompt_tokens
    response.usage_metadata.candidates_token_count = completion_tokens
    return response


def _make_client(**kwargs: Any) -> GeminiClient:
    """Create a GeminiClient with mocked SDK internals."""
    with patch("autodev.infrastructure.llm.gemini.genai") as mock_genai:
        mock_client_instance = MagicMock()
        mock_genai.Client.return_value = mock_client_instance
        client = GeminiClient(api_key="test-key-123", **kwargs)
    # Re-attach the mock client so tests can configure it.
    client._client = mock_client_instance
    return client


# -- Fixtures -----------------------------------------------------------------


@pytest.fixture
def client() -> GeminiClient:
    """Return a GeminiClient with a mocked SDK."""
    return _make_client()


@pytest.fixture
def mock_response() -> MagicMock:
    """Return a mock GenAI SDK response."""
    return _make_mock_response()


# -- Protocol Compliance -------------------------------------------------------


class TestProtocolCompliance:
    """Verify GeminiClient satisfies the LLMProvider protocol."""

    @pytest.mark.unit
    def test_isinstance_check(self, client: GeminiClient) -> None:
        """GeminiClient should satisfy the LLMProvider protocol."""
        assert isinstance(client, LLMProvider)

    @pytest.mark.unit
    def test_has_model_name_property(self, client: GeminiClient) -> None:
        """GeminiClient must expose model_name."""
        assert hasattr(client, "model_name")
        assert isinstance(client.model_name, str)

    @pytest.mark.unit
    def test_has_generate_method(self, client: GeminiClient) -> None:
        """GeminiClient must have a generate method."""
        assert hasattr(client, "generate")
        assert callable(client.generate)

    @pytest.mark.unit
    def test_has_health_check_method(self, client: GeminiClient) -> None:
        """GeminiClient must have a health_check method."""
        assert hasattr(client, "health_check")
        assert callable(client.health_check)


# -- Constructor ---------------------------------------------------------------


class TestConstructor:
    """Verify constructor validation and configuration."""

    @pytest.mark.unit
    def test_valid_api_key(self) -> None:
        """Should accept a non-empty API key."""
        client = _make_client()
        assert client.model_name == "gemini-2.0-flash"

    @pytest.mark.unit
    def test_empty_api_key_raises(self) -> None:
        """Empty API key should raise LLMAuthenticationError."""
        with pytest.raises(LLMAuthenticationError, match="non-empty"):
            with patch("autodev.infrastructure.llm.gemini.genai"):
                GeminiClient(api_key="")

    @pytest.mark.unit
    def test_none_api_key_raises(self) -> None:
        """None API key should raise LLMAuthenticationError."""
        with pytest.raises(LLMAuthenticationError, match="non-empty"):
            with patch("autodev.infrastructure.llm.gemini.genai"):
                GeminiClient(api_key=None)  # type: ignore[arg-type]

    @pytest.mark.unit
    def test_custom_model(self) -> None:
        """Custom model name should be preserved."""
        client = _make_client(model="gemini-2.5-pro")
        assert client.model_name == "gemini-2.5-pro"

    @pytest.mark.unit
    def test_default_model(self) -> None:
        """Default model should be gemini-2.0-flash."""
        client = _make_client()
        assert client.model_name == "gemini-2.0-flash"


# -- generate() ---------------------------------------------------------------


class TestGenerate:
    """Verify generate() behaviour with mocked SDK."""

    @pytest.mark.unit
    async def test_returns_llm_response(
        self, client: GeminiClient, mock_response: MagicMock
    ) -> None:
        """generate() should return an LLMResponse."""
        client._client.aio.models.generate_content = AsyncMock(return_value=mock_response)

        result = await client.generate([{"role": "user", "content": "Hello"}])

        assert isinstance(result, LLMResponse)
        assert result.content == "Hello from Gemini"
        assert result.model == "gemini-2.0-flash"

    @pytest.mark.unit
    async def test_populates_token_counts(
        self, client: GeminiClient, mock_response: MagicMock
    ) -> None:
        """generate() should extract token usage from the response."""
        client._client.aio.models.generate_content = AsyncMock(return_value=mock_response)

        result = await client.generate([{"role": "user", "content": "Hi"}])

        assert result.prompt_tokens == 10
        assert result.completion_tokens == 20

    @pytest.mark.unit
    async def test_measures_latency(self, client: GeminiClient, mock_response: MagicMock) -> None:
        """generate() should measure and report latency."""
        client._client.aio.models.generate_content = AsyncMock(return_value=mock_response)

        result = await client.generate([{"role": "user", "content": "Hi"}])

        assert result.latency_ms >= 0

    @pytest.mark.unit
    async def test_handles_missing_token_usage(self, client: GeminiClient) -> None:
        """generate() should handle responses without token metadata."""
        response = MagicMock()
        response.text = "No tokens"
        response.usage_metadata = None
        client._client.aio.models.generate_content = AsyncMock(return_value=response)

        result = await client.generate([{"role": "user", "content": "Hi"}])

        assert result.prompt_tokens is None
        assert result.completion_tokens is None

    @pytest.mark.unit
    async def test_permission_error_raises_auth_error(self, client: GeminiClient) -> None:
        """Permission/403 errors should map to LLMAuthenticationError."""
        client._client.aio.models.generate_content = AsyncMock(
            side_effect=Exception("403 Permission denied: API key invalid")
        )

        with pytest.raises(LLMAuthenticationError, match="authentication failed"):
            await client.generate([{"role": "user", "content": "Hi"}])

    @pytest.mark.unit
    async def test_rate_limit_raises_rate_limit_error(self, client: GeminiClient) -> None:
        """429/rate limit errors should map to LLMRateLimitError."""
        client._client.aio.models.generate_content = AsyncMock(
            side_effect=Exception("429 Resource exhausted: rate limit exceeded")
        )

        with pytest.raises(LLMRateLimitError, match="rate limit"):
            await client.generate([{"role": "user", "content": "Hi"}])

    @pytest.mark.unit
    async def test_generic_error_raises_provider_error(self, client: GeminiClient) -> None:
        """Generic exceptions should be wrapped in LLMProviderError."""
        client._client.aio.models.generate_content = AsyncMock(
            side_effect=RuntimeError("Something broke")
        )

        with pytest.raises(LLMProviderError, match="API error"):
            await client.generate([{"role": "user", "content": "Hi"}])

    @pytest.mark.unit
    async def test_empty_response_raises_response_error(self, client: GeminiClient) -> None:
        """An empty response text should raise LLMResponseError."""
        response = MagicMock()
        response.text = ""
        response.usage_metadata = None
        client._client.aio.models.generate_content = AsyncMock(return_value=response)

        with pytest.raises(LLMResponseError, match="empty response"):
            await client.generate([{"role": "user", "content": "Hi"}])

    @pytest.mark.unit
    async def test_value_error_in_text_raises_response_error(self, client: GeminiClient) -> None:
        """ValueError from response.text should raise LLMResponseError."""
        response = MagicMock()
        type(response).text = property(lambda self: (_ for _ in ()).throw(ValueError("blocked")))
        response.usage_metadata = None
        client._client.aio.models.generate_content = AsyncMock(return_value=response)

        with pytest.raises(LLMResponseError, match="extract text"):
            await client.generate([{"role": "user", "content": "Hi"}])

    @pytest.mark.unit
    async def test_exception_includes_provider_and_model(self, client: GeminiClient) -> None:
        """Raised exceptions should include provider and model metadata."""
        client._client.aio.models.generate_content = AsyncMock(
            side_effect=Exception("403 Permission denied")
        )

        with pytest.raises(LLMAuthenticationError) as exc_info:
            await client.generate([{"role": "user", "content": "Hi"}])

        assert exc_info.value.provider == "gemini"
        assert exc_info.value.model == "gemini-2.0-flash"


# -- health_check() -----------------------------------------------------------


class TestHealthCheck:
    """Verify health_check() behaviour."""

    @pytest.mark.unit
    async def test_returns_true_on_success(self, client: GeminiClient) -> None:
        """health_check should return True when API responds."""
        client._client.aio.models.generate_content = AsyncMock(return_value=MagicMock())

        result = await client.health_check()
        assert result is True

    @pytest.mark.unit
    async def test_returns_false_on_error(self, client: GeminiClient) -> None:
        """health_check should return False on any exception."""
        client._client.aio.models.generate_content = AsyncMock(
            side_effect=Exception("Connection refused")
        )

        result = await client.health_check()
        assert result is False

    @pytest.mark.unit
    async def test_never_raises(self, client: GeminiClient) -> None:
        """health_check must never propagate exceptions."""
        client._client.aio.models.generate_content = AsyncMock(side_effect=RuntimeError("Crash"))

        result = await client.health_check()
        assert result is False


# -- Message Conversion -------------------------------------------------------


class TestBuildContents:
    """Verify _build_contents static method."""

    @pytest.mark.unit
    def test_user_message(self) -> None:
        """User messages should map to role='user'."""
        contents, system = GeminiClient._build_contents([{"role": "user", "content": "Hello"}])
        assert len(contents) == 1
        assert contents[0]["role"] == "user"
        assert contents[0]["parts"] == [{"text": "Hello"}]
        assert system is None

    @pytest.mark.unit
    def test_assistant_maps_to_model(self) -> None:
        """Assistant messages should map to role='model' for Gemini."""
        contents, _system = GeminiClient._build_contents(
            [{"role": "assistant", "content": "Hi there"}]
        )
        assert contents[0]["role"] == "model"

    @pytest.mark.unit
    def test_system_extracted_as_instruction(self) -> None:
        """System messages should be extracted as system_instruction."""
        contents, system = GeminiClient._build_contents(
            [
                {"role": "system", "content": "You are a planner."},
                {"role": "user", "content": "Build an app"},
            ]
        )
        assert len(contents) == 1  # Only the user message
        assert contents[0]["role"] == "user"
        assert system == "You are a planner."

    @pytest.mark.unit
    def test_system_only(self) -> None:
        """System-only messages should produce system_instruction only."""
        contents, system = GeminiClient._build_contents(
            [{"role": "system", "content": "Instructions only"}]
        )
        assert contents == []
        assert system == "Instructions only"

    @pytest.mark.unit
    def test_multi_turn_conversation(self) -> None:
        """Multi-turn conversations should preserve order."""
        contents, system = GeminiClient._build_contents(
            [
                {"role": "user", "content": "Hello"},
                {"role": "assistant", "content": "Hi"},
                {"role": "user", "content": "How are you?"},
            ]
        )
        assert len(contents) == 3
        assert contents[0]["role"] == "user"
        assert contents[1]["role"] == "model"
        assert contents[2]["role"] == "user"
        assert system is None

    @pytest.mark.unit
    def test_multiple_system_messages_joined(self) -> None:
        """Multiple system messages should be joined."""
        _contents, system = GeminiClient._build_contents(
            [
                {"role": "system", "content": "Rule 1"},
                {"role": "system", "content": "Rule 2"},
                {"role": "user", "content": "Go"},
            ]
        )
        assert system is not None
        assert "Rule 1" in system
        assert "Rule 2" in system
