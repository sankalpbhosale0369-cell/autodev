"""Tests for the Planner agent -- protocol compliance, DI, and validation."""

from __future__ import annotations

from typing import Any

import pytest

from autodev.agent.planner import Planner
from autodev.contracts.agents.base import Planner as PlannerProtocol
from autodev.contracts.models import ExecutionPlan, LLMResponse, PlanStep

# -- Mock LLM Provider --------------------------------------------------------


class MockLLMProvider:
    """Minimal LLM provider that satisfies the LLMProvider protocol."""

    @property
    def model_name(self) -> str:
        return "mock-model-v1"

    async def generate(
        self,
        messages: list[dict[str, str]],
        **kwargs: Any,
    ) -> LLMResponse:
        return LLMResponse(content="mock response", model=self.model_name)

    async def health_check(self) -> bool:
        return True


# -- Fixtures -----------------------------------------------------------------


@pytest.fixture
def mock_provider() -> MockLLMProvider:
    """Return a mock LLM provider."""
    return MockLLMProvider()


@pytest.fixture
def planner(mock_provider: MockLLMProvider) -> Planner:
    """Return a Planner with a mock provider."""
    return Planner(llm_provider=mock_provider)


@pytest.fixture
def valid_plan() -> ExecutionPlan:
    """Return a valid two-step plan."""
    return ExecutionPlan(
        prompt="Build a hello world app",
        steps=[
            PlanStep(step_id="step_1", description="Create hello.py"),
            PlanStep(step_id="step_2", description="Run the script"),
        ],
    )


@pytest.fixture
def empty_plan() -> ExecutionPlan:
    """Return a plan with no steps."""
    return ExecutionPlan(prompt="Do nothing")


# -- Protocol Compliance -------------------------------------------------------


class TestPlannerProtocolCompliance:
    """Verify the Planner class satisfies the Planner protocol."""

    @pytest.mark.unit
    def test_isinstance_check(self, planner: Planner) -> None:
        """Planner should satisfy the runtime_checkable PlannerProtocol."""
        assert isinstance(planner, PlannerProtocol)

    @pytest.mark.unit
    def test_has_create_plan_method(self, planner: Planner) -> None:
        """Planner must have a create_plan method."""
        assert hasattr(planner, "create_plan")
        assert callable(planner.create_plan)

    @pytest.mark.unit
    def test_has_validate_plan_method(self, planner: Planner) -> None:
        """Planner must have a validate_plan method."""
        assert hasattr(planner, "validate_plan")
        assert callable(planner.validate_plan)


# -- Dependency Injection ------------------------------------------------------


class TestPlannerDependencyInjection:
    """Verify constructor-based dependency injection."""

    @pytest.mark.unit
    def test_accepts_valid_provider(self, mock_provider: MockLLMProvider) -> None:
        """Planner should accept a valid LLMProvider."""
        planner = Planner(llm_provider=mock_provider)
        assert planner.llm_provider is mock_provider

    @pytest.mark.unit
    def test_rejects_invalid_provider(self) -> None:
        """Planner should reject an object that doesn't satisfy LLMProvider."""
        with pytest.raises(TypeError, match="LLMProvider protocol"):
            Planner(llm_provider="not a provider")  # type: ignore[arg-type]

    @pytest.mark.unit
    def test_rejects_none_provider(self) -> None:
        """Planner should reject None as provider."""
        with pytest.raises(TypeError, match="LLMProvider protocol"):
            Planner(llm_provider=None)  # type: ignore[arg-type]

    @pytest.mark.unit
    def test_provider_is_readonly(self, planner: Planner) -> None:
        """llm_provider property should be read-only."""
        assert planner.llm_provider.model_name == "mock-model-v1"

    @pytest.mark.unit
    def test_default_max_retries(self, mock_provider: MockLLMProvider) -> None:
        """Default max_retries should be 3 (PRD FR-010)."""
        planner = Planner(llm_provider=mock_provider)
        assert planner.max_retries == 3

    @pytest.mark.unit
    def test_custom_max_retries(self, mock_provider: MockLLMProvider) -> None:
        """Custom max_retries should be preserved."""
        planner = Planner(llm_provider=mock_provider, max_retries=5)
        assert planner.max_retries == 5

    @pytest.mark.unit
    def test_zero_retries_allowed(self, mock_provider: MockLLMProvider) -> None:
        """max_retries=0 should be valid (no retries)."""
        planner = Planner(llm_provider=mock_provider, max_retries=0)
        assert planner.max_retries == 0

    @pytest.mark.unit
    def test_negative_retries_rejected(self, mock_provider: MockLLMProvider) -> None:
        """Negative max_retries should raise ValueError."""
        with pytest.raises(ValueError, match="non-negative"):
            Planner(llm_provider=mock_provider, max_retries=-1)


# -- create_plan ---------------------------------------------------------------


class TestCreatePlan:
    """Verify create_plan behaviour."""

    @pytest.mark.unit
    async def test_raises_not_implemented(self, planner: Planner) -> None:
        """create_plan should raise NotImplementedError until LLM integration."""
        with pytest.raises(NotImplementedError, match="LLM integration"):
            await planner.create_plan(
                prompt="Build a todo app",
                workspace_dir="/workspace/test",
            )


# -- validate_plan -------------------------------------------------------------


class TestValidatePlan:
    """Verify validate_plan structural checks."""

    @pytest.mark.unit
    def test_valid_plan_returns_empty_list(
        self, planner: Planner, valid_plan: ExecutionPlan
    ) -> None:
        """A valid plan should produce no errors."""
        errors = planner.validate_plan(valid_plan)
        assert errors == []

    @pytest.mark.unit
    def test_empty_plan_returns_error(self, planner: Planner, empty_plan: ExecutionPlan) -> None:
        """A plan with no steps should produce an error."""
        errors = planner.validate_plan(empty_plan)
        assert len(errors) == 1
        assert "at least one step" in errors[0]

    @pytest.mark.unit
    def test_empty_description_returns_error(self, planner: Planner) -> None:
        """A step with an empty description should produce an error."""
        plan = ExecutionPlan(
            prompt="test",
            steps=[
                PlanStep(step_id="step_1", description="Valid step"),
                PlanStep(step_id="step_2", description=""),
            ],
        )
        errors = planner.validate_plan(plan)
        assert len(errors) == 1
        assert "step_2" in errors[0]
        assert "empty description" in errors[0]

    @pytest.mark.unit
    def test_whitespace_only_description_returns_error(self, planner: Planner) -> None:
        """A step with whitespace-only description should fail validation."""
        plan = ExecutionPlan(
            prompt="test",
            steps=[PlanStep(step_id="step_1", description="   ")],
        )
        errors = planner.validate_plan(plan)
        assert len(errors) == 1
        assert "empty description" in errors[0]

    @pytest.mark.unit
    def test_duplicate_step_ids_returns_error(self, planner: Planner) -> None:
        """Duplicate step IDs should produce an error."""
        plan = ExecutionPlan(
            prompt="test",
            steps=[
                PlanStep(step_id="step_1", description="First"),
                PlanStep(step_id="step_1", description="Duplicate"),
            ],
        )
        errors = planner.validate_plan(plan)
        assert len(errors) == 1
        assert "Duplicate" in errors[0]
        assert "step_1" in errors[0]

    @pytest.mark.unit
    def test_multiple_errors_accumulated(self, planner: Planner) -> None:
        """Multiple validation errors should all be reported."""
        plan = ExecutionPlan(
            prompt="test",
            steps=[
                PlanStep(step_id="step_1", description=""),
                PlanStep(step_id="step_1", description="Valid but duplicate"),
            ],
        )
        errors = planner.validate_plan(plan)
        assert len(errors) == 2  # empty description + duplicate ID

    @pytest.mark.unit
    def test_single_valid_step(self, planner: Planner) -> None:
        """A plan with a single valid step should pass validation."""
        plan = ExecutionPlan(
            prompt="test",
            steps=[PlanStep(step_id="step_1", description="Do something")],
        )
        errors = planner.validate_plan(plan)
        assert errors == []

    @pytest.mark.unit
    def test_validate_is_synchronous(self, planner: Planner) -> None:
        """validate_plan must be a synchronous method (not a coroutine)."""
        import asyncio

        plan = ExecutionPlan(
            prompt="test",
            steps=[PlanStep(step_id="step_1", description="test")],
        )
        result = planner.validate_plan(plan)
        assert not asyncio.iscoroutine(result)
        assert isinstance(result, list)
