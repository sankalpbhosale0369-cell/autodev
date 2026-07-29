"""Tool protocol — the contract every tool in the system must satisfy.

Tools are the agent's interface to the outside world.  Every interaction
with the filesystem, terminal, Git, Docker, or any external system goes
through a tool that implements this protocol.

Design decisions
----------------
- Uses ``typing.Protocol`` (structural subtyping) per ARCHITECTURE.md DD-04.
  A class is a valid tool if it has the right shape — no inheritance required.
- ``execute()`` **always returns** a ``ToolResult``, never raises to the caller.
  Errors are captured inside the result.  This ensures the agent can always
  inspect the outcome and decide how to recover.
- ``validate()`` is separated from ``execute()`` so the tool router can
  reject invalid arguments *before* execution, without side effects.

References
----------
- ARCHITECTURE.md §8 — Tool Contract, Tool Execution Flow
- PRD FR-019-FR-036 — Tool-specific requirements
- ARCHITECTURE.md DD-04 — Protocol over ABC
"""

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable

from autodev.contracts.models import ToolResult


@runtime_checkable
class Tool(Protocol):
    """Protocol that every tool implementation must satisfy.

    A tool has a unique name, a human-readable description (used by the
    LLM for tool selection), a parameter schema, and two methods:
    ``validate`` and ``execute``.

    Examples
    --------
    A minimal tool implementation (no inheritance required)::

        class EchoTool:
            name = "echo"
            description = "Echoes the input back."
            parameters = {
                "type": "object",
                "properties": {
                    "message": {"type": "string"}
                },
                "required": ["message"],
            }

            def validate(self, args: dict[str, Any]) -> str | None:
                if "message" not in args:
                    return "Missing required argument: message"
                return None

            def execute(self, args: dict[str, Any]) -> ToolResult:
                return ToolResult(
                    success=True,
                    output=args["message"],
                    tool_name=self.name,
                )
    """

    @property
    def name(self) -> str:
        """Unique identifier for this tool.

        Used by the tool router to dispatch agent actions to the correct
        tool implementation.  Must be stable across versions.

        Examples: ``"terminal"``, ``"write_file"``, ``"read_file"``,
        ``"git"``.
        """
        ...

    @property
    def description(self) -> str:
        """Human-readable description of what this tool does.

        Included in the LLM prompt so the model can decide which tool
        to invoke for a given step.  Should be concise (1-2 sentences)
        and describe the tool's capability, not its implementation.
        """
        ...

    @property
    def parameters(self) -> dict[str, Any]:
        """JSON Schema describing the arguments this tool accepts.

        Used for validation and for LLM function-calling.  Must conform
        to JSON Schema draft 2020-12 or compatible.

        Example::

            {
                "type": "object",
                "properties": {
                    "command": {"type": "string", "description": "Shell command to run"},
                },
                "required": ["command"],
            }
        """
        ...

    def validate(self, args: dict[str, Any]) -> str | None:
        """Validate tool arguments before execution.

        Parameters
        ----------
        args:
            The arguments to validate, as received from the agent.

        Returns
        -------
        str | None
            ``None`` if the arguments are valid.  A human-readable error
            message string if validation fails.  The error message is
            returned to the agent for recovery.

        Notes
        -----
        This method must be **side-effect free**.  It must not execute
        the tool, modify state, or perform I/O.
        """
        ...

    def execute(self, args: dict[str, Any]) -> ToolResult:
        """Execute the tool with the given arguments.

        Parameters
        ----------
        args:
            The validated arguments for this tool invocation.

        Returns
        -------
        ToolResult
            A structured result indicating success or failure.  This
            method **must never raise an exception** to the caller.
            All errors are captured inside the ``ToolResult``.

        Notes
        -----
        Implementations should:

        1. Set ``ToolResult.tool_name`` to ``self.name``.
        2. Measure execution duration and set ``ToolResult.duration_ms``.
        3. Capture all exceptions internally and return them as
           ``ToolResult(success=False, error=str(e))``.
        """
        ...
