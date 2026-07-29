# AutoDev AI — Architecture Document

> **Version:** 1.0  
> **Status:** Approved Foundation  
> **Last Updated:** 2026-07-28  
> **Authors:** AutoDev Engineering Team

---

## Table of Contents

1. [Vision](#1-vision)
2. [Architectural Principles](#2-architectural-principles)
3. [High-Level System Overview](#3-high-level-system-overview)
4. [Component Diagram](#4-component-diagram)
5. [Layer Responsibilities](#5-layer-responsibilities)
6. [Request Lifecycle](#6-request-lifecycle)
7. [Agent Lifecycle](#7-agent-lifecycle)
8. [Tool Execution Flow](#8-tool-execution-flow)
9. [Folder Responsibilities](#9-folder-responsibilities)
10. [Future Expansion Strategy](#10-future-expansion-strategy)
11. [Design Decisions](#11-design-decisions)
12. [Non-Goals for Phase 1](#12-non-goals-for-phase-1)
13. [Risks and Trade-offs](#13-risks-and-trade-offs)

---

## 1. Vision

AutoDev AI is an **autonomous software engineering agent** that transforms natural language prompts into working software.

A user provides a prompt such as:

> *"Build a Library Management System"*

The system will:

1. **Understand** the request and clarify ambiguity
2. **Plan** a step-by-step execution strategy
3. **Generate** source code across multiple files
4. **Execute** terminal commands (install dependencies, run builds)
5. **Read and modify** files on the filesystem
6. **Debug** errors by analysing output and iterating
7. **Test** the generated software
8. **Commit** changes via Git
9. **Deploy** the application

AutoDev AI is not a code-completion tool. It is a **full-cycle software engineering agent** that operates autonomously within a controlled workspace, making decisions, recovering from errors, and delivering working software.

---

## 2. Architectural Principles

These principles govern every design decision in the system.

| # | Principle | Rationale |
|---|-----------|-----------|
| 1 | **No premature abstraction** | Introduce packages and abstractions only when they contain real implementations. Empty scaffolding creates maintenance burden with zero value. |
| 2 | **Clean Architecture** | Dependency arrows always point inward. Inner layers (domain, core) never import from outer layers (api, infrastructure). |
| 3 | **SOLID everywhere** | Single Responsibility, Open/Closed, Liskov Substitution, Interface Segregation, Dependency Inversion — applied at module, class, and function level. |
| 4 | **Composition over inheritance** | Agents compose tools; tools compose actions. Deep inheritance hierarchies are avoided. |
| 5 | **Fail loudly, recover gracefully** | Every tool execution must return a structured result (success/failure). The agent decides how to recover. Errors are never silently swallowed. |
| 6 | **Stateless request handling** | Each agent invocation receives all context it needs. No hidden global state between requests. |
| 7 | **Provider agnostic** | The LLM layer abstracts provider specifics. Switching from Gemini to OpenAI to Anthropic must not require changes in agent or tool code. |
| 8 | **Workspace isolation** | Agents operate within a sandboxed workspace directory. They cannot escape this boundary. |
| 9 | **Observable by default** | Every agent step, tool invocation, and LLM call is logged with structured metadata for debugging and auditability. |
| 10 | **Test-driven confidence** | Every layer has clear testing boundaries. Tools are tested in isolation. Agents are tested with mock LLM responses. |

---

## 3. High-Level System Overview

The system is composed of four conceptual rings, following Clean Architecture:

```mermaid
graph TB
    subgraph Outer["Outer Ring — Interface Adapters"]
        API["FastAPI Server<br/>(api/)"]
        CLI["CLI Interface<br/>(future)"]
    end

    subgraph Middle["Middle Ring — Application Logic"]
        AGENT["Agent System<br/>(services/)"]
        TOOLS["Tool System<br/>(domain/)"]
        PROMPTS["Prompt Templates<br/>(prompts/)"]
    end

    subgraph Inner["Inner Ring — Core"]
        CONFIG["Configuration<br/>(core/config)"]
        LOG["Logging<br/>(core/logging)"]
        EXCEPT["Exceptions<br/>(core/exceptions)"]
    end

    subgraph External["Outer Ring — Frameworks & Drivers"]
        LLM["LLM Providers<br/>(infrastructure/)"]
        FS["File System"]
        TERM["Terminal / Shell"]
        GIT["Git"]
        DOCKER["Docker"]
    end

    API --> AGENT
    CLI --> AGENT
    AGENT --> TOOLS
    AGENT --> PROMPTS
    AGENT --> LLM
    TOOLS --> FS
    TOOLS --> TERM
    TOOLS --> GIT
    TOOLS --> DOCKER
    AGENT --> CONFIG
    AGENT --> LOG

    style Inner fill:#1a1a2e,stroke:#e94560,color:#fff
    style Middle fill:#16213e,stroke:#0f3460,color:#fff
    style Outer fill:#0f3460,stroke:#53a8b6,color:#fff
    style External fill:#533483,stroke:#e94560,color:#fff
```

**Key insight:** The agent (middle ring) orchestrates tools and LLM providers, but knows nothing about HTTP or CLI specifics. The API layer (outer ring) translates HTTP requests into agent invocations.

---

## 4. Component Diagram

This diagram shows the concrete components and how data flows between them during a typical request.

```mermaid
flowchart LR
    USER([User]) -->|"POST /api/v1/agent/run"| SERVER["FastAPI<br/>Server"]
    SERVER -->|"prompt + config"| PLANNER["Planner<br/>Agent"]

    PLANNER -->|"plan steps"| EXECUTOR["Executor<br/>Agent"]

    EXECUTOR -->|"invoke"| TR{Tool Router}

    TR -->|"terminal"| TERMINAL["Terminal<br/>Tool"]
    TR -->|"write_file"| FSWRITE["FileSystem<br/>Tool"]
    TR -->|"read_file"| FSREAD["FileReader<br/>Tool"]
    TR -->|"git"| GITTOOL["Git<br/>Tool"]

    PLANNER -->|"prompt"| LLM["LLM Provider<br/>(Gemini)"]
    EXECUTOR -->|"prompt"| LLM

    TERMINAL -->|"stdout/stderr"| EXECUTOR
    FSWRITE -->|"result"| EXECUTOR
    FSREAD -->|"file contents"| EXECUTOR
    GITTOOL -->|"result"| EXECUTOR

    EXECUTOR -->|"step results"| PLANNER
    PLANNER -->|"final output"| SERVER
    SERVER -->|"response"| USER

    style PLANNER fill:#e94560,stroke:#fff,color:#fff
    style EXECUTOR fill:#0f3460,stroke:#fff,color:#fff
    style LLM fill:#533483,stroke:#fff,color:#fff
    style TERMINAL fill:#1a1a2e,stroke:#53a8b6,color:#fff
    style FSWRITE fill:#1a1a2e,stroke:#53a8b6,color:#fff
    style FSREAD fill:#1a1a2e,stroke:#53a8b6,color:#fff
    style GITTOOL fill:#1a1a2e,stroke:#53a8b6,color:#fff
```

---

## 5. Layer Responsibilities

### 5.1 Core (`core/`)

The innermost layer. Pure cross-cutting concerns with **zero business logic**.

| Module | Responsibility |
|--------|---------------|
| `config.py` | Environment-driven settings via pydantic-settings. Singleton access. |
| `logging.py` | Structured stdlib logging configuration. Called once at startup. |
| `exceptions.py` | Base exception hierarchy. All domain/service exceptions subclass these. |

**Dependency rule:** Core imports nothing from the application. Everything imports from core.

### 5.2 Domain (`domain/`)

Business entities, value objects, and **abstract interfaces (ports)**.

In the context of AutoDev AI:
- **Entities:** `ToolResult`, `PlanStep`, `AgentAction`, `FileOperation`
- **Ports (interfaces):** `BaseTool` protocol, `BaseLLMProvider` protocol
- **Value objects:** `ToolName`, `StepStatus`, `WorkspacePath`

**Dependency rule:** Domain imports only from `core/`. Never from `services/`, `api/`, or `infrastructure/`.

### 5.3 Services (`services/`)

Application-level orchestration. This is where **agents live**.

| Future Component | Responsibility |
|-----------------|---------------|
| Planner Agent | Decomposes a user prompt into an ordered list of execution steps |
| Executor Agent | Iterates through plan steps, selects tools, handles errors, loops until done |
| Tool Router | Maps tool names to concrete tool implementations |

**Dependency rule:** Services import from `domain/` and `core/`. Never from `api/` or `infrastructure/` directly — only through injected ports.

### 5.4 Infrastructure (`infrastructure/`)

Concrete **adapters** that implement domain ports.

| Future Component | Responsibility |
|-----------------|---------------|
| Gemini Provider | Implements `BaseLLMProvider` for Google Gemini API |
| OpenAI Provider | Implements `BaseLLMProvider` for OpenAI API (future) |

**Dependency rule:** Infrastructure implements interfaces defined in `domain/`. It imports from `domain/` and `core/`.

### 5.5 API (`api/`)

HTTP interface. Translates HTTP requests into service calls and service responses into HTTP responses.

| Component | Responsibility |
|-----------|---------------|
| `v1/endpoints/` | Route handlers — thin functions that delegate to services |
| `v1/schemas/` | Pydantic request/response models (API contracts) |
| `v1/router.py` | Aggregates all versioned endpoint routers |
| `dependencies.py` | FastAPI `Depends()` callables for dependency injection |

**Dependency rule:** API imports from `services/`, `domain/`, and `core/`. It is the outermost application layer.

### 5.6 Prompts (`prompts/`)

Prompt templates for AI agents. Separated from agent logic to enable:
- Independent iteration on prompts without touching agent code
- A/B testing of different prompt strategies
- Clear ownership boundary (prompt engineering vs. software engineering)

| Future Component | Responsibility |
|-----------------|---------------|
| Planner prompts | System + user prompt templates for plan generation |
| Coder prompts | Templates for code generation and modification |
| Reviewer prompts | Templates for code review and quality assessment |
| Debugger prompts | Templates for error analysis and fix generation |

**Dependency rule:** Prompts are pure data (strings/templates). They import nothing. Agents import from prompts.

---

## 6. Request Lifecycle

This is the end-to-end flow when a user submits a prompt.

```mermaid
sequenceDiagram
    actor User
    participant API as FastAPI Server
    participant Planner as Planner Agent
    participant LLM as LLM Provider
    participant Executor as Executor Agent
    participant Tool as Tool (Terminal / FS)

    User->>API: POST /api/v1/agent/run<br/>{"prompt": "Build a todo app"}

    API->>Planner: run(prompt, workspace)

    Planner->>LLM: generate_plan(system_prompt, user_prompt)
    LLM-->>Planner: Plan [Step 1, Step 2, ..., Step N]

    loop For each Step in Plan
        Planner->>Executor: execute_step(step)

        Executor->>LLM: decide_action(step, context)
        LLM-->>Executor: Action {tool: "write_file", args: {...}}

        Executor->>Tool: execute(action)
        Tool-->>Executor: ToolResult {success: true, output: "..."}

        alt Tool Failed
            Executor->>LLM: analyse_error(error, context)
            LLM-->>Executor: Recovery Action
            Executor->>Tool: execute(recovery_action)
            Tool-->>Executor: ToolResult
        end

        Executor-->>Planner: StepResult {status: "completed"}
    end

    Planner-->>API: AgentResult {steps_completed: N, output: "..."}
    API-->>User: 200 OK {result: "..."}
```

### Key Design Properties

1. **The Planner never executes tools directly.** It delegates to the Executor.
2. **The Executor never generates plans.** It executes individual steps.
3. **Error recovery is local.** The Executor retries a failed step before escalating to the Planner.
4. **The API layer is a thin adapter.** It maps HTTP to service calls — no business logic.

---

## 7. Agent Lifecycle

An agent progresses through well-defined states during its lifetime.

```mermaid
stateDiagram-v2
    [*] --> Initialising: Agent created

    Initialising --> Planning: Prompt received
    Planning --> Executing: Plan generated

    Executing --> ToolCall: Step requires tool
    ToolCall --> Executing: Tool returned result

    Executing --> Reasoning: LLM decision needed
    Reasoning --> Executing: Action decided

    Executing --> ErrorRecovery: Tool or LLM error
    ErrorRecovery --> Executing: Recovery succeeded
    ErrorRecovery --> Failed: Max retries exceeded

    Executing --> Completed: All steps done

    Completed --> [*]
    Failed --> [*]
```

### State Descriptions

| State | Description |
|-------|-------------|
| **Initialising** | Agent is constructed with its configuration, workspace path, and LLM provider. |
| **Planning** | The Planner Agent sends the user prompt to the LLM and receives a structured plan. |
| **Executing** | The Executor Agent iterates through plan steps, invoking tools and making decisions. |
| **ToolCall** | A synchronous tool execution is in progress (terminal command, file write, etc.). |
| **Reasoning** | The agent has sent context to the LLM and is waiting for a decision. |
| **ErrorRecovery** | A tool or LLM call has failed. The agent is attempting to recover. |
| **Completed** | All plan steps executed successfully. Results are returned to the caller. |
| **Failed** | Unrecoverable error after exhausting retries. Error details are returned. |

---

## 8. Tool Execution Flow

Tools are the agent's hands. Every interaction with the outside world goes through a tool.

```mermaid
flowchart TD
    AGENT["Agent"] -->|"ToolRequest<br/>{name, args}"| ROUTER["Tool Router"]

    ROUTER -->|"validate"| VALIDATE{"Arguments<br/>Valid?"}

    VALIDATE -->|"Yes"| EXECUTE["Execute Tool"]
    VALIDATE -->|"No"| FAIL_VALIDATION["Return<br/>ValidationError"]

    EXECUTE --> RESULT{"Execution<br/>Successful?"}

    RESULT -->|"Yes"| SUCCESS["Return ToolResult<br/>{success: true,<br/>output: '...'}"]
    RESULT -->|"No"| FAILURE["Return ToolResult<br/>{success: false,<br/>error: '...'}"]

    SUCCESS --> AGENT
    FAILURE --> AGENT
    FAIL_VALIDATION --> AGENT

    style AGENT fill:#e94560,stroke:#fff,color:#fff
    style ROUTER fill:#0f3460,stroke:#fff,color:#fff
    style EXECUTE fill:#1a1a2e,stroke:#53a8b6,color:#fff
```

### Tool Contract

Every tool in the system adheres to a uniform contract:

```
┌─────────────────────────────────────────────────┐
│                  Tool Protocol                   │
├─────────────────────────────────────────────────┤
│  name: str              (unique identifier)      │
│  description: str       (for LLM tool-use)       │
│  parameters: dict       (JSON Schema of args)    │
│                                                   │
│  execute(args) -> ToolResult                      │
│      Always returns, never raises to the agent.   │
│      Captures errors internally.                  │
│      Returns structured success/failure.          │
└─────────────────────────────────────────────────┘
```

### Phase 1 Tools

| Tool | Capability | Safety Boundary |
|------|-----------|-----------------|
| **Terminal** | Execute shell commands | Commands run within the workspace directory. Configurable timeout. Dangerous commands can be blocklisted. |
| **FileSystem (Write)** | Create and modify files | Writes are restricted to the workspace directory. Path traversal is rejected. |
| **FileReader** | Read file contents | Reads are restricted to the workspace directory. Binary files are rejected. Large files are truncated. |

### Future Tools

| Tool | Phase |
|------|-------|
| Git | Phase 2 |
| Docker | Phase 2 |
| Browser | Phase 3 |
| Deployment | Phase 3 |

---

## 9. Folder Responsibilities

This section defines the **current** project structure and each folder's exact purpose.

```
autodev-ai/
│
├── docs/                              # Architecture and design documents
│   └── ARCHITECTURE.md                # This document
│
├── src/autodev/                       # Application source (src layout)
│   │
│   ├── __init__.py                    # Package root
│   ├── __main__.py                    # `python -m autodev` runner
│   ├── main.py                        # Uvicorn ASGI entry-point
│   ├── app.py                         # FastAPI application factory
│   │
│   ├── core/                          # Cross-cutting concerns
│   │   ├── config.py                  # Settings (pydantic-settings + .env)
│   │   ├── logging.py                 # Structured logging setup
│   │   └── exceptions.py             # Base exception hierarchy
│   │
│   ├── api/                           # HTTP interface layer
│   │   ├── dependencies.py            # FastAPI Depends() callables
│   │   └── v1/                        # Version-namespaced API
│   │       ├── router.py              # Aggregate v1 router
│   │       ├── endpoints/             # Route handlers
│   │       │   └── health.py          # GET /api/v1/health
│   │       └── schemas/               # Request/response Pydantic models
│   │           └── health.py          # HealthResponse
│   │
│   ├── domain/                        # Business entities & ports
│   │   ├── models/                    # Entities, value objects
│   │   └── repositories/             # Abstract interfaces (ports)
│   │
│   ├── services/                      # Application logic & orchestration
│   │
│   ├── infrastructure/                # Concrete adapters (LLM providers, etc.)
│   │
│   └── prompts/                       # Prompt templates for AI agents
│
├── tests/                             # Test suite
│   ├── conftest.py                    # Shared fixtures
│   ├── test_config.py                 # Configuration tests
│   └── test_health.py                 # Health endpoint tests
│
├── pyproject.toml                     # Project manifest & tool configuration
├── .env / .env.example                # Environment configuration
├── .gitignore                         # Git ignore rules
├── .pre-commit-config.yaml            # Pre-commit hooks
├── README.md                          # Project overview & quick start
└── uv.lock                           # Dependency lock file
```

### Where Things Go — Decision Guide

| "I need to..." | Put it in... |
|----------------|-------------|
| Add a new API endpoint | `api/v1/endpoints/` + `api/v1/schemas/` |
| Define a tool interface | `domain/models/` (dataclass/protocol) |
| Implement an agent | `services/` |
| Add an LLM provider | `infrastructure/` |
| Write a prompt template | `prompts/` |
| Add a cross-cutting utility | `core/` |
| Add configuration fields | `core/config.py` |
| Add a custom exception | `core/exceptions.py` |

---

## 10. Future Expansion Strategy

New packages and modules are introduced **only when they contain real implementations**. This section defines the planned evolution.

### Phase 1 — Foundation + Core Agent Loop

**Goal:** A user submits a prompt; the system generates a plan and executes it using Terminal, FileSystem, and FileReader tools via Gemini.

| New Code | Location | Description |
|----------|----------|-------------|
| `BaseTool` protocol | `domain/models/tool.py` | Abstract tool contract |
| `ToolResult` model | `domain/models/tool.py` | Structured tool response |
| `PlanStep` model | `domain/models/plan.py` | Single step in an execution plan |
| `BaseLLMProvider` protocol | `domain/models/llm.py` | Abstract LLM interface |
| Terminal tool | `services/tools/terminal.py` | Shell command execution |
| FileSystem tool | `services/tools/filesystem.py` | File write/create/delete |
| FileReader tool | `services/tools/file_reader.py` | File read with safety checks |
| Planner agent | `services/planner.py` | Prompt → Plan via LLM |
| Executor agent | `services/executor.py` | Plan → Execution via tools |
| Gemini provider | `infrastructure/gemini.py` | Google Gemini API adapter |
| Planner prompts | `prompts/planner.py` | System + user templates |
| Coder prompts | `prompts/coder.py` | Code generation templates |
| Agent endpoint | `api/v1/endpoints/agent.py` | POST /api/v1/agent/run |
| Agent schemas | `api/v1/schemas/agent.py` | Request/response models |

### Phase 2 — Extended Tools & Version Control

| New Code | Location | Description |
|----------|----------|-------------|
| Git tool | `services/tools/git.py` | Git operations (init, add, commit, push) |
| Docker tool | `services/tools/docker.py` | Container management |
| Memory system | `services/memory.py` | Conversation history persistence |
| Workspace manager | `services/workspace.py` | Workspace creation, isolation, cleanup |

### Phase 3 — Multi-Agent & Advanced Features

| New Code | Location | Description |
|----------|----------|-------------|
| Reviewer agent | `services/reviewer.py` | Code review via LLM |
| Debugger agent | `services/debugger.py` | Error analysis and fix generation |
| Browser tool | `services/tools/browser.py` | Web browsing for research |
| Multi-agent orchestrator | `services/orchestrator.py` | Coordinates multiple agents |
| Additional LLM providers | `infrastructure/openai.py`, etc. | OpenAI, Anthropic adapters |

### Expansion Rules

1. **No empty packages.** A package is created when its first real module is added.
2. **No speculative abstractions.** An interface is defined when it has at least two implementations, or when testing demands it.
3. **Horizontal scaling by composition.** New tools are registered — not subclassed. New agents are composed — not inherited.

---

## 11. Design Decisions

### DD-01: Why `services/` for agents, not a separate `agents/` package?

**Decision:** Agents live in `services/`.

**Rationale:** In Clean Architecture, the services layer contains application use-cases — orchestration logic that coordinates domain objects and infrastructure. An agent *is* a use-case: it receives a prompt and orchestrates tools and LLM calls to fulfil it. Creating a separate `agents/` package would fragment the application layer into two packages with the same dependency rules, the same abstraction level, and the same relationship to domain and infrastructure. If the system grows to 10+ agents, extracting `agents/` can be revisited. For now, it's premature.

### DD-02: Why `services/tools/` for tool implementations, not `infrastructure/`?

**Decision:** Concrete tools (Terminal, FileSystem, Git) live in `services/tools/`.

**Rationale:** Tools are application logic, not infrastructure adapters. A Terminal tool doesn't adapt an external service — it *is* the service. It orchestrates `subprocess` calls, manages timeouts, sanitises output, and returns structured results. Infrastructure is reserved for adapters that implement abstract ports to external *services* (LLM APIs, databases, message queues). Tools don't implement domain ports — they *are* domain concepts invoked by agents.

### DD-03: Why separate `prompts/` from agent code?

**Decision:** Prompt templates live in their own package.

**Rationale:** Prompt engineering and software engineering have different iteration cycles. A prompt might be revised 20 times in a day while the agent code remains stable. Separating prompts enables:
- Independent version control (clear diffs on prompt changes)
- A/B testing of prompt strategies
- Non-engineer contributors to modify prompts
- Reduced merge conflicts during rapid iteration

### DD-04: Why a `BaseTool` protocol instead of an ABC?

**Decision:** Tools will implement a `Protocol` (structural typing), not an abstract base class.

**Rationale:** Python `Protocol` enables structural subtyping — a class is a valid tool if it has the right methods, without explicit inheritance. This supports composition over inheritance and reduces coupling. A tool written in a separate package doesn't need to import `BaseTool` — it just needs to match the shape.

### DD-05: Why Gemini first, not OpenAI?

**Decision:** Phase 1 integrates Google Gemini as the primary LLM provider.

**Rationale:** Gemini offers strong code generation capabilities with generous free-tier API limits. The `BaseLLMProvider` interface ensures provider-agnostic design — OpenAI, Anthropic, and local models can be added without changing agent code.

### DD-06: Why no LangChain or LangGraph?

**Decision:** AutoDev AI uses direct LLM API integration, not LangChain or LangGraph.

**Rationale:**
- **Control:** Agentic loops require precise control over retries, context management, and error handling. Framework abstractions obscure these.
- **Debuggability:** When an agent fails, the team needs to inspect the exact prompt, response, and decision — not a framework's internal state machine.
- **Simplicity:** A `while` loop with tool dispatch is more robust and understandable than a DAG framework for our use case.
- **Dependency weight:** LangChain brings a large transitive dependency tree that conflicts with the project's minimal-dependency philosophy.

If multi-agent orchestration becomes complex enough to warrant a graph-based framework, LangGraph can be evaluated in Phase 3.

### DD-07: Why application factory pattern?

**Decision:** The FastAPI app is created by `create_app(settings)`, not at module level.

**Rationale:** This is already implemented and enables:
- Test isolation (each test gets a fresh app with overridden settings)
- Multiple configurations without module-level side effects
- Cleaner startup/shutdown lifecycle management

---

## 12. Non-Goals for Phase 1

These are explicitly **out of scope** for Phase 1 and will not be designed, implemented, or scaffolded.

| Non-Goal | Reason |
|----------|--------|
| **Multi-agent collaboration** | Phase 1 uses a single Planner → Executor pipeline. Multi-agent orchestration requires patterns (supervisor, debate, handoff) that should be designed after single-agent is proven. |
| **Persistent memory** | Phase 1 agents are stateless per-request. Memory introduces state management complexity that should be deferred. |
| **User authentication** | The system is a local development tool in Phase 1. Auth is added when a hosted service is needed. |
| **WebSocket streaming** | Phase 1 uses synchronous HTTP request/response. Streaming is a UX enhancement for Phase 2. |
| **Docker sandboxing** | Phase 1 runs tools directly on the host within a workspace directory. Docker sandboxing is a Phase 2 safety enhancement. |
| **Frontend / UI** | Phase 1 is API-only. A web frontend can be built independently against the API contract. |
| **Cost tracking / token budgets** | Useful for production, but premature for Phase 1 development. |
| **Plugin system** | Tools are registered programmatically. A dynamic plugin system is over-engineering for < 10 tools. |
| **Custom model fine-tuning** | Phase 1 uses off-the-shelf LLMs via API. |

---

## 13. Risks and Trade-offs

### Risk Matrix

| Risk | Probability | Impact | Mitigation |
|------|:-----------:|:------:|------------|
| **LLM generates harmful commands** | Medium | High | Workspace isolation. Command blocklist. Configurable confirmation mode for destructive operations. |
| **LLM hallucination causes infinite loops** | Medium | Medium | Max iterations per step. Max total steps per plan. Token budget limits. |
| **Gemini API rate limits / downtime** | Low | High | Retry with exponential backoff. Provider-agnostic interface enables fallback to alternative LLMs. |
| **Large project context exceeds token limits** | High | Medium | Context windowing. Selective file inclusion. Summarisation of large outputs. Chunked file reading. |
| **Agent writes outside workspace** | Low | Critical | All file/terminal tools enforce workspace-relative path resolution. Path traversal is rejected with an error. |
| **Non-deterministic LLM output breaks parsing** | Medium | Medium | Structured output (JSON mode) where possible. Robust parsing with fallback. Retry on parse failure. |
| **Dependency on a single LLM provider** | Low | Medium | `BaseLLMProvider` interface decouples agent logic from provider specifics. Multiple providers planned for Phase 2. |

### Key Trade-offs

| Trade-off | Choice Made | Alternative Rejected | Why |
|-----------|-------------|---------------------|-----|
| **Direct API vs. LangChain** | Direct API calls | LangChain/LangGraph | Maximum control, debuggability, minimal dependencies |
| **Synchronous vs. async tool execution** | Synchronous (one tool at a time) | Parallel tool execution | Simpler reasoning. Parallel execution adds race conditions and complicates error recovery. Can be revisited. |
| **Workspace-on-host vs. Docker sandbox** | Host workspace (Phase 1) | Docker sandbox | Faster development loop. Docker isolation added in Phase 2 when the core agent loop is proven. |
| **Flat services vs. deep module hierarchy** | Flat (`services/planner.py`) | Nested (`services/agents/planner/agent.py`) | Fewer files, faster navigation, less import ceremony. Restructure when complexity demands it. |
| **Single planner-executor vs. flexible agent graph** | Fixed two-agent pipeline | Configurable agent DAG | A simple pipeline is sufficient for Phase 1. Over-engineering the orchestration before proving the agent loop is a known failure mode in AI system design. |

---

*This document is a living artefact. It will be updated as the system evolves through each phase.*
