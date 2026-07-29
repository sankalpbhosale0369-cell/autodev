"""Agent contracts — protocols for planner and executor agents.

The agent system follows a two-agent pipeline (ARCHITECTURE.md §6):

1. **Planner** — receives a user prompt, produces an ``ExecutionPlan``.
2. **Executor** — receives a plan, executes steps using tools, returns results.

These are separated because they have different responsibilities and
different relationships to the LLM:

- The Planner asks the LLM *"what should we do?"*
- The Executor asks the LLM *"how should we do this specific step?"*

Design decisions
----------------
- Protocols, not ABCs — consistent with ARCHITECTURE.md DD-04.
- ``Planner.create_plan()`` is **async** because it calls the LLM.
- ``Planner.validate_plan()`` is **sync** — pure structural validation.
- ``Executor`` is intentionally NOT defined here.  The executor's shape
  depends on implementation details (tool router, retry logic) that should
  not be locked into a protocol until Phase 1 implementation is underway.
  Defining it prematurely would violate the "no premature abstraction"
  principle (ARCHITECTURE.md §2, Principle 1).

References
----------
- ARCHITECTURE.md §6 — Request Lifecycle (Planner → Executor)
- ARCHITECTURE.md §7 — Agent Lifecycle states
- PRD FR-006-FR-011 — Plan generation requirements
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from autodev.contracts.models import ExecutionPlan


@runtime_checkable
class Planner(Protocol):
    """Protocol for the planner agent.

    The planner is responsible for decomposing a user's natural language
    prompt into a structured ``ExecutionPlan`` — an ordered list of
    concrete steps that the executor can iterate through.

    The planner interacts with the LLM but **never executes tools
    directly** (ARCHITECTURE.md §6, Key Design Property 1).
    """

    async def create_plan(self, prompt: str, workspace_dir: str) -> ExecutionPlan:
        """Generate an execution plan from a natural language prompt.

        Parameters
        ----------
        prompt:
            The user's natural language request (e.g.,
            ``"Build a Python REST API for a bookstore"``).
        workspace_dir:
            Absolute path to the workspace directory where the agent
            will operate.  Used to provide filesystem context to the LLM.

        Returns
        -------
        ExecutionPlan
            A structured plan with ordered steps.

        Raises
        ------
        PlanGenerationError
            If the LLM fails to produce a valid plan after retries
            (see PRD FR-010).

        Notes
        -----
        Implementations should:

        1. Load the appropriate system prompt from ``prompts/``.
        2. Send the prompt to the LLM provider.
        3. Parse the LLM response into an ``ExecutionPlan``.
        4. Retry up to 3 times on parse failure (PRD FR-010).

        References
        ----------
        - PRD FR-006, FR-007, FR-009, FR-010
        """
        ...

    def validate_plan(self, plan: ExecutionPlan) -> list[str]:
        """Validate a plan's structural integrity.

        Checks that the plan has at least one step, that each step has
        a description, and that step IDs are unique.

        Parameters
        ----------
        plan:
            The execution plan to validate.

        Returns
        -------
        list[str]
            A list of validation error messages.  An empty list means
            the plan is valid.

        Notes
        -----
        This method is **synchronous** and **side-effect free**.  It
        performs only structural validation — it does not call the LLM
        or execute any tools.
        """
        ...
