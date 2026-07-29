"""Planner agent -- converts user prompts into structured execution plans.

The Planner is the first stage of the two-agent pipeline described in
ARCHITECTURE.md SS6.  It receives a natural language prompt and produces
an ``ExecutionPlan`` -- an ordered list of steps that the Executor will
carry out.

The Planner:

- **Does** interact with the LLM to generate plans.
- **Does not** execute tools, modify files, or run commands.
- **Does not** know about concrete LLM providers (Gemini, OpenAI).
  It depends only on the ``LLMProvider`` protocol.

Dependency injection
--------------------
The Planner receives its ``LLMProvider`` through the constructor.
This enables:

- Testing with a mock provider (no API keys required).
- Swapping providers without changing planner code.
- Multiple planner instances with different models.

References
----------
- ARCHITECTURE.md SS6 -- Request Lifecycle (Planner -> Executor)
- ARCHITECTURE.md DD-01 -- Agents live in services/
- PRD FR-006-FR-011 -- Plan generation requirements
"""

from __future__ import annotations

import logging

from autodev.contracts.llm.base import LLMProvider
from autodev.contracts.models import ExecutionPlan

logger = logging.getLogger(__name__)


class Planner:
    """Concrete planner agent that satisfies the ``Planner`` protocol.

    Decomposes a user's natural language prompt into a structured
    ``ExecutionPlan`` by consulting an LLM provider.

    Parameters
    ----------
    llm_provider:
        An LLM provider that satisfies the ``LLMProvider`` protocol.
        Injected via constructor -- the Planner never instantiates
        a provider itself.
    max_retries:
        Maximum number of retries when the LLM returns an unparseable
        response (PRD FR-010).  Defaults to 3.

    Examples
    --------
    ::

        from autodev.agent.planner import Planner

        planner = Planner(llm_provider=my_gemini_provider)
        plan = await planner.create_plan(
            prompt="Build a todo app",
            workspace_dir="/workspace/todo",
        )

    Raises
    ------
    TypeError
        If ``llm_provider`` does not satisfy the ``LLMProvider`` protocol.
    ValueError
        If ``max_retries`` is negative.
    """

    def __init__(
        self,
        llm_provider: LLMProvider,
        *,
        max_retries: int = 3,
    ) -> None:
        if not isinstance(llm_provider, LLMProvider):
            msg = (
                f"llm_provider must satisfy the LLMProvider protocol, "
                f"got {type(llm_provider).__name__}"
            )
            raise TypeError(msg)

        if max_retries < 0:
            msg = f"max_retries must be non-negative, got {max_retries}"
            raise ValueError(msg)

        self._llm_provider = llm_provider
        self._max_retries = max_retries

        logger.info(
            "Planner initialised (model=%s, max_retries=%d)",
            self._llm_provider.model_name,
            self._max_retries,
        )

    # -- Protocol properties --------------------------------------------------

    @property
    def llm_provider(self) -> LLMProvider:
        """Return the injected LLM provider (read-only)."""
        return self._llm_provider

    @property
    def max_retries(self) -> int:
        """Return the maximum number of LLM retry attempts."""
        return self._max_retries

    # -- Planner protocol methods ---------------------------------------------

    async def create_plan(self, prompt: str, workspace_dir: str) -> ExecutionPlan:
        """Generate an execution plan from a natural language prompt.

        This method will:

        1. Load the system prompt from ``prompts/``.
        2. Send the prompt to the LLM provider via ``generate()``.
        3. Parse the LLM response into an ``ExecutionPlan``.
        4. Retry up to ``max_retries`` times on parse failure.

        Parameters
        ----------
        prompt:
            The user's natural language request.
        workspace_dir:
            Absolute path to the workspace directory.

        Returns
        -------
        ExecutionPlan
            A structured plan with ordered steps.

        Raises
        ------
        NotImplementedError
            Always -- LLM integration is not yet implemented.

        References
        ----------
        - PRD FR-006, FR-007, FR-009, FR-010
        """
        raise NotImplementedError(
            "Planner.create_plan() requires LLM integration, "
            "which will be implemented when the Gemini provider is ready."
        )

    def validate_plan(self, plan: ExecutionPlan) -> list[str]:
        """Validate a plan's structural integrity.

        Performs synchronous, side-effect-free checks:

        - Plan must have at least one step.
        - Every step must have a non-empty description.
        - Step IDs must be unique.

        Parameters
        ----------
        plan:
            The execution plan to validate.

        Returns
        -------
        list[str]
            A list of validation error messages.  An empty list means
            the plan is valid.
        """
        errors: list[str] = []

        # -- Must have at least one step
        if plan.total_steps == 0:
            errors.append("Plan must have at least one step.")
            return errors

        # -- Every step must have a description
        for step in plan.steps:
            if not step.description.strip():
                errors.append(f"Step '{step.step_id}' has an empty description.")

        # -- Step IDs must be unique
        seen_ids: set[str] = set()
        for step in plan.steps:
            if step.step_id in seen_ids:
                errors.append(f"Duplicate step ID: '{step.step_id}'.")
            seen_ids.add(step.step_id)

        return errors
