"""Tests for contract models — verifying immutability, defaults, and structure."""

from __future__ import annotations

import pytest

from autodev.contracts.models import (
    AgentResult,
    ExecutionPlan,
    ExecutionStatus,
    LLMResponse,
    PlanStep,
    StepResult,
    ToolResult,
)

# ─── ExecutionStatus ─────────────────────────────────────────────────────────


class TestExecutionStatus:
    """ExecutionStatus enum tests."""

    @pytest.mark.unit
    def test_values_match_api_contract(self) -> None:
        """Status values must match the PRD FR-043 API contract."""
        assert ExecutionStatus.COMPLETED == "completed"
        assert ExecutionStatus.FAILED == "failed"
        assert ExecutionStatus.PARTIAL == "partial"

    @pytest.mark.unit
    def test_all_expected_statuses_exist(self) -> None:
        """All lifecycle statuses should be defined."""
        expected = {"pending", "running", "completed", "failed", "partial", "skipped"}
        actual = {s.value for s in ExecutionStatus}
        assert actual == expected


# ─── ToolResult ──────────────────────────────────────────────────────────────


class TestToolResult:
    """ToolResult model tests."""

    @pytest.mark.unit
    def test_success_result(self) -> None:
        """A successful tool result should carry output."""
        result = ToolResult(success=True, output="hello", tool_name="echo")
        assert result.success is True
        assert result.output == "hello"
        assert result.error == ""
        assert result.tool_name == "echo"

    @pytest.mark.unit
    def test_failure_result(self) -> None:
        """A failed tool result should carry an error message."""
        result = ToolResult(success=False, error="file not found", tool_name="read_file")
        assert result.success is False
        assert result.output == ""
        assert result.error == "file not found"

    @pytest.mark.unit
    def test_immutability(self) -> None:
        """ToolResult must be frozen — mutation raises an error."""
        result = ToolResult(success=True, output="ok")
        with pytest.raises(Exception):  # noqa: B017
            result.success = False  # type: ignore[misc]

    @pytest.mark.unit
    def test_exit_code_defaults_to_none(self) -> None:
        """Non-terminal tools should have exit_code=None."""
        result = ToolResult(success=True)
        assert result.exit_code is None

    @pytest.mark.unit
    def test_exit_code_for_terminal(self) -> None:
        """Terminal tool results should carry an exit code."""
        result = ToolResult(success=True, exit_code=0, tool_name="terminal")
        assert result.exit_code == 0


# ─── PlanStep ────────────────────────────────────────────────────────────────


class TestPlanStep:
    """PlanStep model tests."""

    @pytest.mark.unit
    def test_creation(self) -> None:
        """A plan step should store its fields correctly."""
        step = PlanStep(
            step_id="step_1",
            description="Create hello.py",
            tool="write_file",
            args={"file_path": "hello.py", "content": "print('hello')"},
        )
        assert step.step_id == "step_1"
        assert step.description == "Create hello.py"
        assert step.tool == "write_file"
        assert step.args["file_path"] == "hello.py"

    @pytest.mark.unit
    def test_default_status_is_pending(self) -> None:
        """New plan steps should default to PENDING status."""
        step = PlanStep(step_id="step_1", description="Do something")
        assert step.status == ExecutionStatus.PENDING

    @pytest.mark.unit
    def test_immutability(self) -> None:
        """PlanStep must be frozen."""
        step = PlanStep(step_id="step_1", description="test")
        with pytest.raises(Exception):  # noqa: B017
            step.description = "changed"  # type: ignore[misc]


# ─── ExecutionPlan ───────────────────────────────────────────────────────────


class TestExecutionPlan:
    """ExecutionPlan model tests."""

    @pytest.mark.unit
    def test_total_steps(self) -> None:
        """total_steps should return the number of steps."""
        plan = ExecutionPlan(
            prompt="Build a todo app",
            steps=[
                PlanStep(step_id="step_1", description="Create file"),
                PlanStep(step_id="step_2", description="Run tests"),
            ],
        )
        assert plan.total_steps == 2

    @pytest.mark.unit
    def test_empty_plan(self) -> None:
        """An empty plan should have total_steps == 0."""
        plan = ExecutionPlan(prompt="Do nothing")
        assert plan.total_steps == 0
        assert plan.steps == []

    @pytest.mark.unit
    def test_created_at_is_populated(self) -> None:
        """created_at should be automatically set."""
        plan = ExecutionPlan(prompt="test")
        assert plan.created_at is not None


# ─── LLMResponse ─────────────────────────────────────────────────────────────


class TestLLMResponse:
    """LLMResponse model tests."""

    @pytest.mark.unit
    def test_creation(self) -> None:
        """An LLM response should store content and metadata."""
        response = LLMResponse(
            content="Here is your plan",
            model="gemini-2.0-flash",
            prompt_tokens=100,
            completion_tokens=50,
            latency_ms=420.5,
        )
        assert response.content == "Here is your plan"
        assert response.model == "gemini-2.0-flash"
        assert response.prompt_tokens == 100
        assert response.completion_tokens == 50
        assert response.latency_ms == 420.5

    @pytest.mark.unit
    def test_optional_token_counts(self) -> None:
        """Token counts should default to None when not provided."""
        response = LLMResponse(content="hello")
        assert response.prompt_tokens is None
        assert response.completion_tokens is None

    @pytest.mark.unit
    def test_raw_excluded_from_serialisation(self) -> None:
        """The raw field should not appear in model_dump() output."""
        response = LLMResponse(
            content="test",
            raw={"provider_specific": "data"},
        )
        dumped = response.model_dump()
        assert "raw" not in dumped


# ─── StepResult & AgentResult ────────────────────────────────────────────────


class TestStepResult:
    """StepResult model tests."""

    @pytest.mark.unit
    def test_creation_with_tool_results(self) -> None:
        """A step result should hold tool results from execution."""
        step = PlanStep(step_id="step_1", description="Write file")
        tool_result = ToolResult(success=True, output="written", tool_name="write_file")
        result = StepResult(
            step=step,
            status=ExecutionStatus.COMPLETED,
            tool_results=[tool_result],
        )
        assert result.status == ExecutionStatus.COMPLETED
        assert len(result.tool_results) == 1
        assert result.tool_results[0].success is True


class TestAgentResult:
    """AgentResult model tests."""

    @pytest.mark.unit
    def test_default_status_is_pending(self) -> None:
        """A fresh AgentResult should default to PENDING."""
        result = AgentResult()
        assert result.status == ExecutionStatus.PENDING
        assert result.plan is None
        assert result.step_results == []

    @pytest.mark.unit
    def test_failed_result(self) -> None:
        """A failed agent result should carry an error message."""
        result = AgentResult(
            status=ExecutionStatus.FAILED,
            error="Plan generation failed after 3 retries",
        )
        assert result.status == ExecutionStatus.FAILED
        assert "3 retries" in result.error
