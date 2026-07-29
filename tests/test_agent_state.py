"""Tests for agent state models -- immutability, enums, timestamps, helpers."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from autodev.agent.state import AgentState, AgentStatus, ExecutionContext
from autodev.contracts.models import (
    ExecutionPlan,
    ExecutionStatus,
    LLMResponse,
    PlanStep,
    ToolResult,
)

# -- Fixtures -----------------------------------------------------------------


@pytest.fixture
def context() -> ExecutionContext:
    """Return a minimal ExecutionContext for testing."""
    return ExecutionContext(
        workspace_dir="/workspace/test",
        user_prompt="Build a hello world app",
    )


@pytest.fixture
def plan() -> ExecutionPlan:
    """Return a two-step ExecutionPlan for testing."""
    return ExecutionPlan(
        prompt="Build a hello world app",
        steps=[
            PlanStep(step_id="step_1", description="Create file", tool="write_file"),
            PlanStep(step_id="step_2", description="Run script", tool="terminal"),
        ],
    )


@pytest.fixture
def state(context: ExecutionContext) -> AgentState:
    """Return a minimal AgentState for testing."""
    return AgentState(execution_context=context)


# -- AgentStatus Enum ---------------------------------------------------------


class TestAgentStatus:
    """AgentStatus enum tests."""

    @pytest.mark.unit
    def test_all_expected_values_exist(self) -> None:
        """All 7 lifecycle phases must be defined."""
        expected = {
            "idle",
            "planning",
            "executing",
            "waiting_for_tool",
            "waiting_for_llm",
            "completed",
            "failed",
        }
        actual = {s.value for s in AgentStatus}
        assert actual == expected

    @pytest.mark.unit
    def test_string_representation(self) -> None:
        """AgentStatus values should be lowercase strings."""
        assert AgentStatus.IDLE == "idle"
        assert AgentStatus.WAITING_FOR_TOOL == "waiting_for_tool"

    @pytest.mark.unit
    def test_distinct_from_execution_status(self) -> None:
        """AgentStatus and ExecutionStatus are separate enums."""
        assert AgentStatus.COMPLETED == "completed"
        assert ExecutionStatus.COMPLETED == "completed"
        # Same string value, but different enum types
        assert type(AgentStatus.COMPLETED) is not type(ExecutionStatus.COMPLETED)


# -- ExecutionContext ---------------------------------------------------------


class TestExecutionContext:
    """ExecutionContext model tests."""

    @pytest.mark.unit
    def test_creation(self) -> None:
        """Context should store workspace and prompt."""
        ctx = ExecutionContext(
            workspace_dir="/workspace/project",
            user_prompt="Build a REST API",
        )
        assert ctx.workspace_dir == "/workspace/project"
        assert ctx.user_prompt == "Build a REST API"

    @pytest.mark.unit
    def test_auto_generated_request_id(self) -> None:
        """request_id should be auto-generated if not provided."""
        ctx = ExecutionContext(
            workspace_dir="/workspace/test",
            user_prompt="test",
        )
        assert ctx.request_id  # non-empty
        assert len(ctx.request_id) == 32  # uuid4 hex

    @pytest.mark.unit
    def test_custom_request_id(self) -> None:
        """A custom request_id should be preserved."""
        ctx = ExecutionContext(
            request_id="custom-123",
            workspace_dir="/workspace/test",
            user_prompt="test",
        )
        assert ctx.request_id == "custom-123"

    @pytest.mark.unit
    def test_unique_request_ids(self) -> None:
        """Two contexts should have different auto-generated IDs."""
        ctx1 = ExecutionContext(workspace_dir="/w", user_prompt="a")
        ctx2 = ExecutionContext(workspace_dir="/w", user_prompt="b")
        assert ctx1.request_id != ctx2.request_id

    @pytest.mark.unit
    def test_timestamps_are_timezone_aware(self) -> None:
        """Timestamps must be timezone-aware (UTC)."""
        ctx = ExecutionContext(
            workspace_dir="/workspace/test",
            user_prompt="test",
        )
        assert ctx.created_at.tzinfo is not None
        assert ctx.updated_at.tzinfo is not None

    @pytest.mark.unit
    def test_timestamps_are_utc(self) -> None:
        """Timestamps should be in UTC."""
        ctx = ExecutionContext(
            workspace_dir="/workspace/test",
            user_prompt="test",
        )
        assert ctx.created_at.tzinfo == UTC

    @pytest.mark.unit
    def test_timestamps_are_recent(self) -> None:
        """Auto-generated timestamps should be close to now."""
        before = datetime.now(UTC)
        ctx = ExecutionContext(
            workspace_dir="/workspace/test",
            user_prompt="test",
        )
        after = datetime.now(UTC)
        assert before <= ctx.created_at <= after

    @pytest.mark.unit
    def test_custom_timestamps(self) -> None:
        """Custom timestamps should be preserved."""
        ts = datetime(2026, 1, 1, tzinfo=UTC)
        ctx = ExecutionContext(
            workspace_dir="/workspace/test",
            user_prompt="test",
            created_at=ts,
            updated_at=ts,
        )
        assert ctx.created_at == ts
        assert ctx.updated_at == ts

    @pytest.mark.unit
    def test_immutability(self) -> None:
        """ExecutionContext must be frozen."""
        ctx = ExecutionContext(
            workspace_dir="/workspace/test",
            user_prompt="test",
        )
        with pytest.raises(Exception):  # noqa: B017
            ctx.user_prompt = "changed"  # type: ignore[misc]

    @pytest.mark.unit
    def test_serialization(self) -> None:
        """Context should serialize to dict without errors."""
        ctx = ExecutionContext(
            workspace_dir="/workspace/test",
            user_prompt="test",
        )
        data = ctx.model_dump()
        assert data["workspace_dir"] == "/workspace/test"
        assert data["user_prompt"] == "test"
        assert "request_id" in data
        assert "created_at" in data

    @pytest.mark.unit
    def test_json_round_trip(self) -> None:
        """Context should survive JSON serialization and deserialization."""
        ctx = ExecutionContext(
            workspace_dir="/workspace/test",
            user_prompt="Build an app",
        )
        json_str = ctx.model_dump_json()
        restored = ExecutionContext.model_validate_json(json_str)
        assert restored.workspace_dir == ctx.workspace_dir
        assert restored.user_prompt == ctx.user_prompt
        assert restored.request_id == ctx.request_id


# -- AgentState ---------------------------------------------------------------


class TestAgentState:
    """AgentState model tests."""

    @pytest.mark.unit
    def test_default_status_is_idle(self, state: AgentState) -> None:
        """A new AgentState should start in IDLE status."""
        assert state.status == AgentStatus.IDLE

    @pytest.mark.unit
    def test_no_plan_by_default(self, state: AgentState) -> None:
        """A new AgentState should have no plan."""
        assert state.execution_plan is None
        assert state.has_plan is False

    @pytest.mark.unit
    def test_empty_lists_by_default(self, state: AgentState) -> None:
        """All list fields should default to empty."""
        assert state.completed_steps == []
        assert state.failed_steps == []
        assert state.tool_results == []
        assert state.llm_responses == []
        assert state.errors == []

    @pytest.mark.unit
    def test_metadata_defaults_to_empty(self, state: AgentState) -> None:
        """Metadata should default to an empty dict."""
        assert state.metadata == {}

    @pytest.mark.unit
    def test_current_step_index_starts_at_zero(self, state: AgentState) -> None:
        """Step index should start at 0."""
        assert state.current_step_index == 0

    @pytest.mark.unit
    def test_immutability(self, state: AgentState) -> None:
        """AgentState must be frozen."""
        with pytest.raises(Exception):  # noqa: B017
            state.status = AgentStatus.PLANNING  # type: ignore[misc]

    @pytest.mark.unit
    def test_model_copy_produces_new_state(self, state: AgentState, plan: ExecutionPlan) -> None:
        """model_copy should produce a new state without mutating the original."""
        new_state = state.model_copy(
            update={
                "status": AgentStatus.PLANNING,
                "execution_plan": plan,
            }
        )
        # Original unchanged
        assert state.status == AgentStatus.IDLE
        assert state.execution_plan is None
        # New state updated
        assert new_state.status == AgentStatus.PLANNING
        assert new_state.execution_plan is plan

    @pytest.mark.unit
    def test_context_preserved_after_copy(
        self, state: AgentState, context: ExecutionContext
    ) -> None:
        """model_copy should preserve the execution context."""
        new_state = state.model_copy(update={"status": AgentStatus.EXECUTING})
        assert new_state.execution_context.request_id == context.request_id
        assert new_state.execution_context.user_prompt == context.user_prompt


# -- AgentState Helper Properties ---------------------------------------------


class TestAgentStateHelpers:
    """Tests for AgentState pure helper properties."""

    @pytest.mark.unit
    def test_is_terminal_completed(self, state: AgentState) -> None:
        """COMPLETED should be a terminal state."""
        s = state.model_copy(update={"status": AgentStatus.COMPLETED})
        assert s.is_terminal is True

    @pytest.mark.unit
    def test_is_terminal_failed(self, state: AgentState) -> None:
        """FAILED should be a terminal state."""
        s = state.model_copy(update={"status": AgentStatus.FAILED})
        assert s.is_terminal is True

    @pytest.mark.unit
    def test_is_not_terminal_executing(self, state: AgentState) -> None:
        """EXECUTING should not be a terminal state."""
        s = state.model_copy(update={"status": AgentStatus.EXECUTING})
        assert s.is_terminal is False

    @pytest.mark.unit
    def test_is_not_terminal_idle(self, state: AgentState) -> None:
        """IDLE should not be a terminal state."""
        assert state.is_terminal is False

    @pytest.mark.unit
    def test_total_tool_calls_empty(self, state: AgentState) -> None:
        """total_tool_calls should be 0 when no tools have been called."""
        assert state.total_tool_calls == 0

    @pytest.mark.unit
    def test_total_tool_calls_with_results(self, state: AgentState) -> None:
        """total_tool_calls should count all tool results."""
        results = [
            ToolResult(success=True, tool_name="terminal"),
            ToolResult(success=False, tool_name="write_file", error="fail"),
        ]
        s = state.model_copy(update={"tool_results": results})
        assert s.total_tool_calls == 2

    @pytest.mark.unit
    def test_total_llm_calls(self, state: AgentState) -> None:
        """total_llm_calls should count all LLM responses."""
        responses = [
            LLMResponse(content="plan", model="gemini"),
            LLMResponse(content="action", model="gemini"),
        ]
        s = state.model_copy(update={"llm_responses": responses})
        assert s.total_llm_calls == 2

    @pytest.mark.unit
    def test_has_plan_false_when_no_plan(self, state: AgentState) -> None:
        """has_plan should be False before planning."""
        assert state.has_plan is False

    @pytest.mark.unit
    def test_has_plan_true_when_plan_set(self, state: AgentState, plan: ExecutionPlan) -> None:
        """has_plan should be True after a plan is set."""
        s = state.model_copy(update={"execution_plan": plan})
        assert s.has_plan is True

    @pytest.mark.unit
    def test_next_step_none_without_plan(self, state: AgentState) -> None:
        """next_step should be None when there is no plan."""
        assert state.next_step is None

    @pytest.mark.unit
    def test_next_step_returns_current_index(self, state: AgentState, plan: ExecutionPlan) -> None:
        """next_step should return current_step_index when steps remain."""
        s = state.model_copy(update={"execution_plan": plan})
        assert s.next_step == 0

    @pytest.mark.unit
    def test_next_step_none_when_all_done(self, state: AgentState, plan: ExecutionPlan) -> None:
        """next_step should be None when all steps are processed."""
        s = state.model_copy(
            update={
                "execution_plan": plan,
                "current_step_index": 2,  # plan has 2 steps
            }
        )
        assert s.next_step is None

    @pytest.mark.unit
    def test_steps_remaining_no_plan(self, state: AgentState) -> None:
        """steps_remaining should be 0 when there is no plan."""
        assert state.steps_remaining == 0

    @pytest.mark.unit
    def test_steps_remaining_with_plan(self, state: AgentState, plan: ExecutionPlan) -> None:
        """steps_remaining should reflect unprocessed steps."""
        s = state.model_copy(update={"execution_plan": plan})
        assert s.steps_remaining == 2

    @pytest.mark.unit
    def test_steps_remaining_mid_execution(self, state: AgentState, plan: ExecutionPlan) -> None:
        """steps_remaining should decrease as steps are processed."""
        s = state.model_copy(update={"execution_plan": plan, "current_step_index": 1})
        assert s.steps_remaining == 1

    @pytest.mark.unit
    def test_steps_remaining_all_done(self, state: AgentState, plan: ExecutionPlan) -> None:
        """steps_remaining should be 0 when all steps are processed."""
        s = state.model_copy(update={"execution_plan": plan, "current_step_index": 2})
        assert s.steps_remaining == 0


# -- Serialization ------------------------------------------------------------


class TestAgentStateSerialization:
    """Tests for AgentState serialization and deserialization."""

    @pytest.mark.unit
    def test_serialize_minimal_state(self, state: AgentState) -> None:
        """A minimal state should serialize without errors."""
        data = state.model_dump()
        assert data["status"] == "idle"
        assert data["execution_context"]["user_prompt"] == "Build a hello world app"
        assert data["execution_plan"] is None
        assert data["current_step_index"] == 0

    @pytest.mark.unit
    def test_serialize_state_with_plan(self, state: AgentState, plan: ExecutionPlan) -> None:
        """A state with a plan should serialize the plan steps."""
        s = state.model_copy(update={"status": AgentStatus.EXECUTING, "execution_plan": plan})
        data = s.model_dump()
        assert data["status"] == "executing"
        assert len(data["execution_plan"]["steps"]) == 2

    @pytest.mark.unit
    def test_json_round_trip(self, state: AgentState, plan: ExecutionPlan) -> None:
        """State should survive JSON serialization and deserialization."""
        s = state.model_copy(
            update={
                "status": AgentStatus.EXECUTING,
                "execution_plan": plan,
                "current_step_index": 1,
                "errors": ["Something went wrong"],
            }
        )
        json_str = s.model_dump_json()
        restored = AgentState.model_validate_json(json_str)
        assert restored.status == AgentStatus.EXECUTING
        assert restored.execution_plan is not None
        assert restored.execution_plan.total_steps == 2
        assert restored.current_step_index == 1
        assert restored.errors == ["Something went wrong"]
        assert restored.execution_context.request_id == s.execution_context.request_id

    @pytest.mark.unit
    def test_serialize_with_tool_results(self, state: AgentState) -> None:
        """Tool results should serialize correctly."""
        results = [
            ToolResult(
                success=True,
                output="hello world",
                tool_name="terminal",
                exit_code=0,
                duration_ms=150.5,
            ),
        ]
        s = state.model_copy(update={"tool_results": results})
        data = s.model_dump()
        assert len(data["tool_results"]) == 1
        assert data["tool_results"][0]["tool_name"] == "terminal"
        assert data["tool_results"][0]["exit_code"] == 0
