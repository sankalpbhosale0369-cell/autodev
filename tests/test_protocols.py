"""Tests for contract protocols — verifying structural typing works correctly."""

from __future__ import annotations

from typing import Any

import pytest

from autodev.contracts.agents.base import Planner
from autodev.contracts.llm.base import LLMProvider
from autodev.contracts.models import ExecutionPlan, LLMResponse, PlanStep, ToolResult
from autodev.contracts.tools.base import Tool

# ─── Tool Protocol ───────────────────────────────────────────────────────────


class _FakeTool:
    """Minimal tool that satisfies the Tool protocol via structural typing."""

    @property
    def name(self) -> str:
        return "fake_tool"

    @property
    def description(self) -> str:
        return "A fake tool for testing."

    @property
    def parameters(self) -> dict[str, Any]:
        return {"type": "object", "properties": {}}

    def validate(self, args: dict[str, Any]) -> str | None:
        return None

    def execute(self, args: dict[str, Any]) -> ToolResult:
        return ToolResult(success=True, output="done", tool_name=self.name)


class TestToolProtocol:
    """Verify that structural subtyping works for the Tool protocol."""

    @pytest.mark.unit
    def test_fake_tool_satisfies_protocol(self) -> None:
        """A class with the right shape should be recognised as a Tool."""
        tool = _FakeTool()
        assert isinstance(tool, Tool)

    @pytest.mark.unit
    def test_tool_can_validate(self) -> None:
        """validate() should return None for valid args."""
        tool = _FakeTool()
        assert tool.validate({}) is None

    @pytest.mark.unit
    def test_tool_can_execute(self) -> None:
        """execute() should return a ToolResult."""
        tool = _FakeTool()
        result = tool.execute({"key": "value"})
        assert isinstance(result, ToolResult)
        assert result.success is True

    @pytest.mark.unit
    def test_non_tool_does_not_satisfy_protocol(self) -> None:
        """An object without the required methods should not match."""

        class _NotATool:
            name = "not_a_tool"

        assert not isinstance(_NotATool(), Tool)


# ─── LLMProvider Protocol ───────────────────────────────────────────────────


class _FakeLLMProvider:
    """Minimal LLM provider that satisfies the LLMProvider protocol."""

    @property
    def model_name(self) -> str:
        return "fake-model"

    async def generate(
        self,
        messages: list[dict[str, str]],
        **kwargs: Any,
    ) -> LLMResponse:
        return LLMResponse(content="Mock response", model=self.model_name)

    async def health_check(self) -> bool:
        return True


class TestLLMProviderProtocol:
    """Verify structural subtyping for the LLMProvider protocol."""

    @pytest.mark.unit
    def test_fake_provider_satisfies_protocol(self) -> None:
        """A class with the right shape should be recognised as an LLMProvider."""
        provider = _FakeLLMProvider()
        assert isinstance(provider, LLMProvider)

    @pytest.mark.unit
    async def test_provider_can_generate(self) -> None:
        """generate() should return an LLMResponse."""
        provider = _FakeLLMProvider()
        response = await provider.generate([{"role": "user", "content": "Hello"}])
        assert isinstance(response, LLMResponse)
        assert response.content == "Mock response"

    @pytest.mark.unit
    async def test_provider_health_check(self) -> None:
        """health_check() should return a boolean."""
        provider = _FakeLLMProvider()
        assert await provider.health_check() is True


# ─── Planner Protocol ───────────────────────────────────────────────────────


class _FakePlanner:
    """Minimal planner that satisfies the Planner protocol."""

    async def create_plan(self, prompt: str, workspace_dir: str) -> ExecutionPlan:
        return ExecutionPlan(
            prompt=prompt,
            steps=[
                PlanStep(step_id="step_1", description="Do something"),
            ],
        )

    def validate_plan(self, plan: ExecutionPlan) -> list[str]:
        errors: list[str] = []
        if plan.total_steps == 0:
            errors.append("Plan has no steps")
        return errors


class TestPlannerProtocol:
    """Verify structural subtyping for the Planner protocol."""

    @pytest.mark.unit
    def test_fake_planner_satisfies_protocol(self) -> None:
        """A class with the right shape should be recognised as a Planner."""
        planner = _FakePlanner()
        assert isinstance(planner, Planner)

    @pytest.mark.unit
    async def test_planner_can_create_plan(self) -> None:
        """create_plan() should return an ExecutionPlan."""
        planner = _FakePlanner()
        plan = await planner.create_plan("Build an app", "/workspace/test")
        assert isinstance(plan, ExecutionPlan)
        assert plan.total_steps == 1

    @pytest.mark.unit
    def test_planner_can_validate_plan(self) -> None:
        """validate_plan() should return a list of errors."""
        planner = _FakePlanner()
        empty_plan = ExecutionPlan(prompt="test")
        errors = planner.validate_plan(empty_plan)
        assert len(errors) == 1
        assert "no steps" in errors[0]

    @pytest.mark.unit
    def test_planner_validates_good_plan(self) -> None:
        """validate_plan() should return empty list for a valid plan."""
        planner = _FakePlanner()
        good_plan = ExecutionPlan(
            prompt="test",
            steps=[PlanStep(step_id="step_1", description="Do stuff")],
        )
        errors = planner.validate_plan(good_plan)
        assert errors == []
