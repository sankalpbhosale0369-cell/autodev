"""Contracts package — protocols, interfaces, and shared models.

This package defines the stable contracts that all components in the system
implement.  It contains:

- **Protocols** — structural interfaces for tools, agents, and LLM providers
- **Models** — immutable data classes shared across layers (ToolResult, PlanStep, etc.)

Dependency rule: contracts imports only from ``core/``.  Every other layer
may import from contracts.
"""
