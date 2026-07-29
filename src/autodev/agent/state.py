"""Agent state -- immutable state object for the autonomous agent lifecycle.

This module defines the complete execution state of an AutoDev AI agent.
The state captures everything needed to understand where an agent run is,
what it has done, and what remains.

All models are **frozen** (immutable).  State transitions produce new
state objects via ``model_copy(update={...})``, making the state
compatible with event-sourcing patterns and LangGraph's functional
state model.

Design
------
The state is split into three layers:

1. ``AgentStatus`` -- the agent's lifecycle phase (enum).
2. ``ExecutionContext`` -- request-scoped metadata that never changes
   after creation (request ID, workspace, prompt).
3. ``AgentState`` -- the complete mutable-via-copy state object that
   the orchestrator (LangGraph, planner, executor) evolves over time.

``AgentState`` composes ``ExecutionContext`` and references contract
models (``ExecutionPlan``, ``ToolResult``, ``LLMResponse``,
``StepResult``) without duplicating them.

References
----------
- ARCHITECTURE.md SS7 -- Agent Lifecycle states
- PRD FR-006-FR-018 -- Plan generation and execution
- PRD FR-043-FR-046 -- Response and logging
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from enum import StrEnum

from pydantic import BaseModel, Field

from autodev.contracts.models import (
    ExecutionPlan,
    LLMResponse,
    StepResult,
    ToolResult,
)

# -- Agent Lifecycle Enum -----------------------------------------------------


class AgentStatus(StrEnum):
    """Lifecycle phase of the agent.

    Maps directly to the state diagram in ARCHITECTURE.md SS7.
    These are **agent-level** states (where the agent is in its
    lifecycle), distinct from ``ExecutionStatus`` which tracks
    individual step/run outcomes.

    Transitions::

        IDLE -> PLANNING -> EXECUTING -> COMPLETED
                                     -> FAILED
                         -> WAITING_FOR_TOOL -> EXECUTING
                         -> WAITING_FOR_LLM  -> EXECUTING
    """

    IDLE = "idle"
    """Agent has been created but has not started processing."""

    PLANNING = "planning"
    """Agent is generating an execution plan via the LLM."""

    EXECUTING = "executing"
    """Agent is executing plan steps."""

    WAITING_FOR_TOOL = "waiting_for_tool"
    """Agent has invoked a tool and is waiting for the result."""

    WAITING_FOR_LLM = "waiting_for_llm"
    """Agent has sent a prompt to the LLM and is waiting for a response."""

    COMPLETED = "completed"
    """Agent has finished all steps successfully."""

    FAILED = "failed"
    """Agent has encountered an unrecoverable error."""


# -- Execution Context --------------------------------------------------------


class ExecutionContext(BaseModel):
    """Request-scoped metadata that is fixed for the lifetime of an agent run.

    Created once when a request arrives and never mutated.  Provides
    the identity and configuration for the run.

    Attributes
    ----------
    request_id:
        Unique identifier for this agent run.  Generated automatically
        if not provided.
    workspace_dir:
        Absolute path to the workspace directory where the agent
        operates.  All file and terminal operations are restricted
        to this directory.
    user_prompt:
        The original natural language prompt from the user.
    created_at:
        Timezone-aware timestamp of when this context was created.
    updated_at:
        Timezone-aware timestamp of the last state transition.
        Starts equal to ``created_at``.

    References
    ----------
    - PRD FR-001, FR-002 -- prompt and workspace_dir from API request
    - ARCHITECTURE.md SS8 -- workspace isolation
    """

    model_config = {"frozen": True}

    request_id: str = Field(default_factory=lambda: uuid.uuid4().hex)
    workspace_dir: str
    user_prompt: str
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


# -- Agent State --------------------------------------------------------------


class AgentState(BaseModel):
    """Complete execution state of an autonomous agent run.

    This is the **single source of truth** for the agent's progress.
    Every component (planner, executor, tool router, LangGraph node)
    reads from and produces new copies of this state.

    The state is **immutable**.  Transitions produce a new ``AgentState``
    via ``model_copy(update={...})``::

        new_state = state.model_copy(update={"status": AgentStatus.EXECUTING})

    This design makes the state compatible with:

    - **LangGraph** -- nodes receive state and return updated state.
    - **Event sourcing** -- each transition is a new snapshot.
    - **Testing** -- states can be constructed and compared without
      side effects.

    Attributes
    ----------
    status:
        Current lifecycle phase of the agent.
    execution_context:
        Request-scoped metadata (prompt, workspace, request ID).
    execution_plan:
        The plan generated by the planner.  ``None`` until planning
        completes.
    current_step_index:
        Zero-based index of the step currently being executed.
        ``0`` before execution starts.
    completed_steps:
        Ordered list of results for steps that completed successfully.
    failed_steps:
        Ordered list of results for steps that failed after retries.
    tool_results:
        Flat chronological log of every tool invocation across all
        steps (including retries).  Used for observability.
    llm_responses:
        Chronological log of every LLM call made during the run.
        Used for debugging and cost tracking.
    errors:
        Ordered list of error messages encountered during the run.
    metadata:
        Free-form dictionary for extensibility.  Future uses include
        token budgets, retry counters, and feature flags.

    References
    ----------
    - ARCHITECTURE.md SS7 -- Agent Lifecycle
    - PRD FR-043 -- structured execution results
    - PRD FR-044 -- tool execution logs
    - PRD FR-046 -- error reporting
    """

    model_config = {"frozen": True}

    status: AgentStatus = AgentStatus.IDLE
    execution_context: ExecutionContext
    execution_plan: ExecutionPlan | None = None
    current_step_index: int = 0
    completed_steps: list[StepResult] = Field(default_factory=list)
    failed_steps: list[StepResult] = Field(default_factory=list)
    tool_results: list[ToolResult] = Field(default_factory=list)
    llm_responses: list[LLMResponse] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)
    metadata: dict[str, object] = Field(default_factory=dict)

    # -- Pure helper properties -----------------------------------------------

    @property
    def is_terminal(self) -> bool:
        """Return ``True`` if the agent is in a terminal state.

        Terminal states are ``COMPLETED`` and ``FAILED``.  Once in a
        terminal state, no further transitions should occur.
        """
        return self.status in {AgentStatus.COMPLETED, AgentStatus.FAILED}

    @property
    def total_tool_calls(self) -> int:
        """Return the total number of tool invocations so far.

        Used to enforce the max-invocations guard (PRD FR-017: max 50).
        """
        return len(self.tool_results)

    @property
    def total_llm_calls(self) -> int:
        """Return the total number of LLM calls made so far."""
        return len(self.llm_responses)

    @property
    def has_plan(self) -> bool:
        """Return ``True`` if a plan has been generated."""
        return self.execution_plan is not None

    @property
    def next_step(self) -> int | None:
        """Return the index of the next step to execute, or ``None`` if done.

        Returns ``None`` when there is no plan or all steps have been
        processed.
        """
        if self.execution_plan is None:
            return None
        if self.current_step_index >= self.execution_plan.total_steps:
            return None
        return self.current_step_index

    @property
    def steps_remaining(self) -> int:
        """Return the number of steps not yet processed."""
        if self.execution_plan is None:
            return 0
        return max(0, self.execution_plan.total_steps - self.current_step_index)
