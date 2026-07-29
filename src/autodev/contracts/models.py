"""Shared data models used across all contracts.

These models are the common language of the system.  Every layer —
tools, agents, LLM providers, and the API — speaks in terms of these
types.

All models are **immutable** (``frozen=True``) to prevent accidental
mutation after creation.  Use ``.model_copy(update={...})`` when you
need a modified copy.

References
----------
- ARCHITECTURE.md §5.2 — Domain entities: ToolResult, PlanStep, AgentAction
- PRD.md FR-007, FR-023, FR-030, FR-033, FR-043, FR-044
"""

from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum

from pydantic import BaseModel, Field

# ─── Enumerations ────────────────────────────────────────────────────────────


class ExecutionStatus(StrEnum):
    """Status of a plan step, tool invocation, or overall agent run.

    Values align with the API response contract defined in PRD FR-043:
    ``completed``, ``failed``, ``partial``, plus internal states used
    during execution.
    """

    PENDING = "pending"
    """Step has not started yet."""

    RUNNING = "running"
    """Step is currently executing."""

    COMPLETED = "completed"
    """Step finished successfully."""

    FAILED = "failed"
    """Step finished with an unrecoverable error."""

    PARTIAL = "partial"
    """Some steps completed, others failed (used for overall run status)."""

    SKIPPED = "skipped"
    """Step was skipped (e.g., due to a prior failure)."""


# ─── Tool Models ─────────────────────────────────────────────────────────────


class ToolResult(BaseModel):
    """Structured result returned by every tool execution.

    This is the **universal return type** for all tools.  The agent never
    inspects raw exceptions — it reads ``ToolResult`` to decide next steps.

    Attributes
    ----------
    success:
        Whether the tool execution completed without error.
    output:
        Human-readable output on success (stdout, file contents, etc.).
        Empty string on failure.
    error:
        Error message on failure.  Empty string on success.
    tool_name:
        Name of the tool that produced this result.
    duration_ms:
        Wall-clock execution time in milliseconds.
    exit_code:
        Process exit code (terminal tool only).  ``None`` for non-process tools.

    References
    ----------
    - ARCHITECTURE.md §8 — Tool Contract
    - PRD FR-023, FR-030, FR-033, FR-044
    """

    model_config = {"frozen": True}

    success: bool
    output: str = ""
    error: str = ""
    tool_name: str = ""
    duration_ms: float = 0.0
    exit_code: int | None = None


# ─── Plan Models ─────────────────────────────────────────────────────────────


class PlanStep(BaseModel):
    """A single step in an execution plan.

    Each step describes *what* needs to happen but not *how* — the executor
    agent determines the concrete tool invocation at runtime.

    Attributes
    ----------
    step_id:
        Unique sequential identifier (e.g., ``"step_1"``, ``"step_2"``).
    description:
        Human-readable description of what this step accomplishes.
    tool:
        The tool expected to fulfil this step (e.g., ``"terminal"``,
        ``"write_file"``, ``"read_file"``).
    args:
        Tool arguments as a free-form dictionary.  Schema depends on
        the tool.
    status:
        Current execution status of this step.

    References
    ----------
    - ARCHITECTURE.md §6 — Request Lifecycle
    - PRD FR-007, FR-008
    """

    model_config = {"frozen": True}

    step_id: str
    description: str
    tool: str = ""
    args: dict[str, object] = Field(default_factory=dict)
    status: ExecutionStatus = ExecutionStatus.PENDING


class ExecutionPlan(BaseModel):
    """An ordered list of steps produced by the planner agent.

    The plan is the planner's entire output: a structured roadmap that
    the executor agent iterates through.

    Attributes
    ----------
    prompt:
        The original user prompt that generated this plan.
    steps:
        Ordered list of ``PlanStep`` instances.
    created_at:
        Timestamp when the plan was generated.

    References
    ----------
    - ARCHITECTURE.md §6 — Planner generates plan
    - PRD FR-006, FR-007, FR-011
    """

    model_config = {"frozen": True}

    prompt: str
    steps: list[PlanStep] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

    @property
    def total_steps(self) -> int:
        """Return the number of steps in the plan."""
        return len(self.steps)


# ─── LLM Models ─────────────────────────────────────────────────────────────


class LLMResponse(BaseModel):
    """Structured response from an LLM provider.

    Wraps the raw LLM output with metadata required for observability
    and debugging.

    Attributes
    ----------
    content:
        The text content of the LLM's response.
    model:
        The model identifier that produced this response (e.g.,
        ``"gemini-2.0-flash"``).
    prompt_tokens:
        Number of tokens in the input prompt (``None`` if unavailable).
    completion_tokens:
        Number of tokens in the response (``None`` if unavailable).
    latency_ms:
        Round-trip latency in milliseconds.
    raw:
        Optional raw provider-specific response for debugging.
        Not serialised to the API.

    References
    ----------
    - PRD FR-042 — log prompt length, model, latency, token usage
    """

    model_config = {"frozen": True}

    content: str
    model: str = ""
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    latency_ms: float = 0.0
    raw: dict[str, object] = Field(default_factory=dict, exclude=True)


# ─── Agent Result Models ─────────────────────────────────────────────────────


class StepResult(BaseModel):
    """Result of executing a single plan step.

    Combines the step definition with the tool results produced during
    its execution, plus any retries.

    Attributes
    ----------
    step:
        The plan step that was executed.
    status:
        Final status of this step after execution (and any retries).
    tool_results:
        Ordered list of ``ToolResult`` instances produced during execution.
        May contain multiple entries if retries occurred.
    error:
        Human-readable error summary if the step failed.

    References
    ----------
    - ARCHITECTURE.md §6 — Executor returns StepResult to Planner
    - PRD FR-043, FR-044, FR-046
    """

    model_config = {"frozen": True}

    step: PlanStep
    status: ExecutionStatus = ExecutionStatus.PENDING
    tool_results: list[ToolResult] = Field(default_factory=list)
    error: str = ""


class AgentResult(BaseModel):
    """Final result of a complete agent run.

    Returned by the planner to the API layer after all steps have been
    executed (or execution was terminated).

    Attributes
    ----------
    status:
        Overall execution status: ``completed``, ``failed``, or ``partial``.
    plan:
        The execution plan that was generated.
    step_results:
        Results for each executed step, in order.
    total_duration_ms:
        Total wall-clock time for the entire agent run in milliseconds.
    error:
        Top-level error message if the run failed before execution started
        (e.g., plan generation failure).

    References
    ----------
    - ARCHITECTURE.md §6 — Planner returns AgentResult to API
    - PRD FR-043, FR-046
    """

    model_config = {"frozen": True}

    status: ExecutionStatus = ExecutionStatus.PENDING
    plan: ExecutionPlan | None = None
    step_results: list[StepResult] = Field(default_factory=list)
    total_duration_ms: float = 0.0
    error: str = ""
