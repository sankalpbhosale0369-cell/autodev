# AutoDev AI — Product Requirements Document (Phase 1)

> **Document ID:** PRD-001  
> **Version:** 1.0  
> **Status:** Draft  
> **Last Updated:** 2026-07-28  
> **Authors:** AutoDev Product Team  
> **Reviewers:** Engineering Lead, Architecture Lead  
> **Related Documents:** [ARCHITECTURE.md](./ARCHITECTURE.md)

---

## Table of Contents

1. [Executive Summary](#1-executive-summary)
2. [Vision](#2-vision)
3. [Problem Statement](#3-problem-statement)
4. [Goals](#4-goals)
5. [Non-Goals](#5-non-goals)
6. [Target Users](#6-target-users)
7. [Functional Requirements](#7-functional-requirements)
8. [Non-Functional Requirements](#8-non-functional-requirements)
9. [User Stories](#9-user-stories)
10. [Acceptance Criteria](#10-acceptance-criteria)
11. [Success Metrics](#11-success-metrics)
12. [Risks](#12-risks)
13. [Future Scope](#13-future-scope)
14. [Milestones](#14-milestones)

---

## 1. Executive Summary

AutoDev AI is an autonomous software engineering agent that accepts natural language prompts and produces working software. Phase 1 delivers the **core agent loop**: a user submits a prompt via an API, the system generates an execution plan using Google Gemini, and then executes that plan by invoking tools (terminal commands, file reading, file creation, and file modification) within an isolated workspace. The system returns structured execution results and logs to the caller.

Phase 1 does not include Git integration, Docker sandboxing, browser automation, persistent memory, authentication, or multi-agent orchestration. These are deferred to subsequent phases. The focus is on proving that a single planner-executor pipeline can autonomously transform a natural language prompt into working code on disk.

---

## 2. Vision

Software development involves a predictable cycle: understand a requirement, plan the approach, write code, run commands, debug errors, and iterate. Today, developers perform each step manually, using AI assistants only for isolated code suggestions.

AutoDev AI collapses this cycle into a single interaction. A developer provides a prompt — *"Build a REST API for a bookstore with CRUD endpoints"* — and AutoDev AI handles the rest: it creates a plan, writes files, installs dependencies, runs the application, observes errors, fixes them, and iterates until the result is working.

Phase 1 establishes the **minimum viable agent loop** that proves this is possible.

---

## 3. Problem Statement

### 3.1 The Developer's Problem

Developers spend significant time on mechanical, repetitive implementation tasks: scaffolding projects, writing boilerplate, running build commands, reading error messages, and fixing trivial issues. Current AI coding assistants (Copilot, Cursor, Cline) require constant human supervision — they suggest code, but the developer must decide what to create, in which order, and how to handle errors. No commercially available tool can autonomously execute a multi-step plan end-to-end.

### 3.2 The Engineering Problem

Building an autonomous coding agent requires solving four interconnected problems:

1. **Planning** — decomposing a vague natural language prompt into a concrete sequence of file operations and terminal commands.
2. **Tool execution** — safely running shell commands and manipulating files within a controlled workspace.
3. **Error recovery** — detecting when a step fails and deciding whether to retry, modify, or escalate.
4. **Coordination** — connecting the LLM's reasoning with tool execution in a structured loop.

Phase 1 addresses all four at a foundational level.

---

## 4. Goals

| ID | Goal | Measurable Outcome |
|----|------|--------------------|
| G-001 | Deliver a working planner-executor agent loop | A prompt like "Create a Python hello world script" results in a file on disk that runs correctly |
| G-002 | Integrate Google Gemini as the LLM provider | All plan generation and reasoning passes through the Gemini API via a provider-agnostic interface |
| G-003 | Implement three core tools | Terminal, FileSystem (write), and FileReader tools are operational and tested |
| G-004 | Expose the agent via a REST API | `POST /api/v1/agent/run` accepts a prompt and returns structured results |
| G-005 | Enforce workspace isolation | All file and terminal operations are restricted to a designated workspace directory |
| G-006 | Return structured execution results | Every agent run returns a JSON response with plan steps, tool outputs, success/failure status, and execution logs |
| G-007 | Achieve >80% test coverage on new code | All tools, agents, and API endpoints have unit and integration tests |

---

## 5. Non-Goals

The following are **explicitly out of scope** for Phase 1. Including them would increase complexity without validating the core hypothesis (that the agent loop works).

| ID | Non-Goal | Rationale |
|----|----------|-----------|
| NG-001 | Git integration | Version control adds valuable functionality but is not required to prove the core agent loop |
| NG-002 | Docker sandboxing | Phase 1 runs tools directly on the host within a workspace. Docker isolation is a Phase 2 safety enhancement |
| NG-003 | Browser automation | Not needed for code generation workflows |
| NG-004 | Deployment | Deploying generated applications is a Phase 3 capability |
| NG-005 | Persistent memory | Phase 1 agents are stateless per-request. Cross-session memory requires storage design |
| NG-006 | Vector databases | No retrieval-augmented generation in Phase 1 |
| NG-007 | Multi-agent collaboration | Phase 1 uses a fixed planner → executor pipeline. Multi-agent patterns are Phase 3 |
| NG-008 | User authentication | Phase 1 is a local developer tool with no multi-tenancy |
| NG-009 | Background workers / job queues | Agent execution is synchronous within the HTTP request lifecycle |
| NG-010 | Database persistence | No run history, no session storage. Results are returned and forgotten |
| NG-011 | WebSocket / streaming responses | Phase 1 uses standard HTTP request-response |
| NG-012 | Frontend / web UI | Phase 1 is API-only. Swagger UI serves as the development interface |
| NG-013 | Cost tracking / token budgets | Useful for production but premature for Phase 1 |
| NG-014 | Custom model fine-tuning | Phase 1 uses off-the-shelf Gemini models via API |

---

## 6. Target Users

### 6.1 Primary Persona — The Pragmatic Developer

**Name:** Alex  
**Role:** Full-stack developer, 3–8 years of experience  
**Context:** Works on multiple projects. Frequently needs to scaffold new applications, write boilerplate, and automate repetitive coding tasks.  
**Pain point:** Spends 30–60 minutes on tasks that could be described in a single sentence. Existing AI assistants require constant hand-holding.  
**Need:** A tool that takes a natural language description and produces a working project with minimal supervision.

### 6.2 Secondary Persona — The AI Tooling Enthusiast

**Name:** Sam  
**Role:** Developer advocate or AI engineer  
**Context:** Evaluates and builds AI-powered developer tools. Interested in autonomous agent architectures.  
**Pain point:** Existing agent frameworks are opaque and hard to debug. Needs a clean, extensible system to experiment with.  
**Need:** A well-architected, observable agent system that can be extended with new tools and LLM providers.

### 6.3 Anti-Persona — NOT a Target User

- **Enterprise platform engineers** needing multi-tenant, authenticated, audited systems (Phase 1 is single-user, local)
- **Non-technical users** expecting a GUI (Phase 1 is API-only)
- **Teams needing CI/CD integration** (Phase 1 has no deployment or Git capabilities)

---

## 7. Functional Requirements

### 7.1 Prompt Ingestion

| ID | Requirement | Priority |
|----|-------------|----------|
| FR-001 | The system shall accept a natural language prompt via `POST /api/v1/agent/run` | P0 |
| FR-002 | The request body shall include a `prompt` field (string, required) and an optional `workspace_dir` field (string) | P0 |
| FR-003 | If `workspace_dir` is not provided, the system shall create a temporary workspace directory | P1 |
| FR-004 | The system shall validate that `prompt` is non-empty and does not exceed 10,000 characters | P1 |
| FR-005 | The system shall validate that `workspace_dir` (if provided) exists and is a writable directory | P0 |

### 7.2 Plan Generation

| ID | Requirement | Priority |
|----|-------------|----------|
| FR-006 | The system shall send the user prompt to the configured LLM provider to generate an execution plan | P0 |
| FR-007 | The execution plan shall be a structured list of steps, where each step has a description, expected tool, and arguments | P0 |
| FR-008 | Each plan step shall have a unique sequential identifier (e.g., step_1, step_2) | P1 |
| FR-009 | The planner shall use a configurable system prompt loaded from the prompts package | P0 |
| FR-010 | If the LLM returns an unparseable response, the system shall retry up to 3 times before failing | P1 |
| FR-011 | The plan shall be included in the final response returned to the caller | P0 |

### 7.3 Plan Execution

| ID | Requirement | Priority |
|----|-------------|----------|
| FR-012 | The system shall execute plan steps sequentially in order | P0 |
| FR-013 | For each step, the executor shall determine the appropriate tool and arguments via LLM reasoning | P0 |
| FR-014 | The executor shall invoke the selected tool and capture the result | P0 |
| FR-015 | If a tool execution fails, the executor shall attempt error recovery by sending the error to the LLM for a revised action (max 3 retries per step) | P1 |
| FR-016 | If all retries for a step are exhausted, the executor shall mark the step as failed and continue to the next step (best-effort execution) | P1 |
| FR-017 | The executor shall enforce a maximum of 50 total tool invocations per agent run to prevent infinite loops | P0 |
| FR-018 | The executor shall enforce a maximum execution time of 5 minutes per agent run (configurable) | P1 |

### 7.4 Terminal Tool

| ID | Requirement | Priority |
|----|-------------|----------|
| FR-019 | The terminal tool shall execute shell commands in the workspace directory | P0 |
| FR-020 | The terminal tool shall capture stdout, stderr, and exit code | P0 |
| FR-021 | The terminal tool shall enforce a per-command timeout of 30 seconds (configurable) | P0 |
| FR-022 | The terminal tool shall set the working directory to the workspace directory | P0 |
| FR-023 | The terminal tool shall return a `ToolResult` with success status, stdout, stderr, and exit code | P0 |
| FR-024 | The terminal tool shall reject commands containing path traversal patterns that escape the workspace (e.g., `rm -rf /`, `cd /etc`) | P1 |

### 7.5 FileSystem Tool (Write)

| ID | Requirement | Priority |
|----|-------------|----------|
| FR-025 | The filesystem tool shall create new files within the workspace directory | P0 |
| FR-026 | The filesystem tool shall overwrite existing files within the workspace directory | P0 |
| FR-027 | The filesystem tool shall create intermediate directories if they do not exist | P0 |
| FR-028 | The filesystem tool shall reject any file path that resolves outside the workspace directory | P0 |
| FR-029 | The filesystem tool shall accept `file_path` (relative to workspace) and `content` (string) as arguments | P0 |
| FR-030 | The filesystem tool shall return a `ToolResult` indicating success or failure with the absolute path of the written file | P0 |

### 7.6 FileReader Tool

| ID | Requirement | Priority |
|----|-------------|----------|
| FR-031 | The file reader tool shall read the contents of a file within the workspace directory | P0 |
| FR-032 | The file reader tool shall reject any file path that resolves outside the workspace directory | P0 |
| FR-033 | The file reader tool shall return the file contents as a string in the `ToolResult` output | P0 |
| FR-034 | The file reader tool shall reject binary files and return an appropriate error message | P1 |
| FR-035 | The file reader tool shall truncate files larger than 100KB and indicate truncation in the result | P1 |
| FR-036 | The file reader tool shall return a clear error if the file does not exist | P0 |

### 7.7 LLM Integration

| ID | Requirement | Priority |
|----|-------------|----------|
| FR-037 | The system shall integrate with Google Gemini as the LLM provider | P0 |
| FR-038 | The LLM provider shall implement a provider-agnostic interface (`BaseLLMProvider` protocol) | P0 |
| FR-039 | The Gemini provider shall use the API key from environment configuration (`GEMINI_API_KEY`) | P0 |
| FR-040 | The Gemini provider shall support configurable model selection (e.g., `gemini-2.0-flash`, `gemini-2.5-pro`) | P1 |
| FR-041 | The LLM provider shall handle API errors (rate limits, timeouts, server errors) with retry and exponential backoff | P1 |
| FR-042 | The LLM provider shall log every request and response for observability (prompt length, model, latency, token usage if available) | P1 |

### 7.8 Response & Logging

| ID | Requirement | Priority |
|----|-------------|----------|
| FR-043 | The API response shall include: overall status (`completed` / `failed` / `partial`), list of plan steps with their status, tool execution logs per step, and total execution time | P0 |
| FR-044 | Each tool execution log entry shall include: tool name, arguments, result (success/failure), output/error, and execution duration | P0 |
| FR-045 | The system shall log every agent step, tool invocation, and LLM call to structured stdout logs | P0 |
| FR-046 | On failure, the response shall include the error message and the step at which the failure occurred | P0 |

---

## 8. Non-Functional Requirements

### 8.1 Performance

| ID | Requirement | Target |
|----|-------------|--------|
| NFR-001 | API response time for the health endpoint | < 50ms (p99) |
| NFR-002 | Agent run completion time for a simple prompt (< 5 steps) | < 60 seconds |
| NFR-003 | Agent run completion time for a complex prompt (10–20 steps) | < 5 minutes |
| NFR-004 | Terminal tool command execution overhead (excluding command runtime) | < 100ms |
| NFR-005 | File read/write tool execution time for files < 100KB | < 50ms |

### 8.2 Reliability

| ID | Requirement | Target |
|----|-------------|--------|
| NFR-006 | The system shall not crash on LLM API errors | Errors are captured and returned in the response |
| NFR-007 | The system shall not crash on tool execution errors | Errors are captured in `ToolResult` and returned to the agent |
| NFR-008 | The system shall enforce maximum retries to prevent infinite loops | Max 3 retries per step, max 50 tool invocations per run |
| NFR-009 | The system shall enforce execution timeouts | Configurable per-command and per-run timeouts |

### 8.3 Security

| ID | Requirement | Target |
|----|-------------|--------|
| NFR-010 | All file operations shall be restricted to the workspace directory | Path traversal attacks are rejected |
| NFR-011 | Terminal commands shall execute within the workspace directory | Working directory is always the workspace |
| NFR-012 | The Gemini API key shall never appear in logs or API responses | Key is loaded from environment only |
| NFR-013 | The system shall not expose internal stack traces in API responses | Production error responses are sanitised |

### 8.4 Observability

| ID | Requirement | Target |
|----|-------------|--------|
| NFR-014 | Every LLM call shall be logged with: model, prompt length, response length, latency | Structured log output |
| NFR-015 | Every tool invocation shall be logged with: tool name, arguments, result, duration | Structured log output |
| NFR-016 | Agent lifecycle transitions shall be logged | start → planning → executing → completed/failed |

### 8.5 Testability

| ID | Requirement | Target |
|----|-------------|--------|
| NFR-017 | All tools shall be testable in isolation without an LLM connection | Tools accept plain arguments and return `ToolResult` |
| NFR-018 | Agents shall be testable with mock LLM providers | `BaseLLMProvider` protocol enables mock injection |
| NFR-019 | Test coverage for new Phase 1 code shall be ≥ 80% | Measured by `pytest-cov` |
| NFR-020 | All tests shall pass in CI without external API keys | LLM calls are mocked in unit tests |

### 8.6 Maintainability

| ID | Requirement | Target |
|----|-------------|--------|
| NFR-021 | All source code shall pass Ruff linting with zero errors | Enforced by pre-commit and CI |
| NFR-022 | All source code shall pass Black formatting with zero changes | Enforced by pre-commit and CI |
| NFR-023 | All public functions and classes shall have docstrings | Enforced by code review |
| NFR-024 | The codebase shall follow the layer boundaries defined in ARCHITECTURE.md | No inner-layer imports from outer layers |

---

## 9. User Stories

| ID | As a... | I want to... | So that... |
|----|---------|-------------|-----------|
| US-001 | developer | submit a natural language prompt describing a project I want built | the system generates and writes the project files for me |
| US-002 | developer | receive a structured plan before execution begins | I can understand what the agent intends to do |
| US-003 | developer | see the execution results for each step in the plan | I can verify what was done and debug failures |
| US-004 | developer | specify a workspace directory for the generated output | the files are created where I want them |
| US-005 | developer | have terminal commands executed automatically | I don't need to manually run installs, builds, or tests |
| US-006 | developer | have files created and modified automatically | I don't need to copy-paste generated code |
| US-007 | developer | see tool execution logs including stdout and stderr | I can debug issues when commands fail |
| US-008 | developer | have the system retry failed steps automatically | transient errors don't require me to re-run the entire prompt |
| US-009 | developer | have a maximum execution time per run | a stuck agent doesn't hang indefinitely |
| US-010 | developer | know that file operations are restricted to my workspace | the agent cannot modify files outside the project directory |
| US-011 | API consumer | hit a health endpoint to check service status | I can integrate AutoDev AI into my toolchain with health monitoring |
| US-012 | developer | use the Swagger UI to test the agent API | I can experiment without writing a client |

---

## 10. Acceptance Criteria

### 10.1 Core Agent Loop

| ID | Criteria | Validates |
|----|----------|-----------|
| AC-001 | Given a prompt "Create a Python file called hello.py that prints Hello World", the system creates `hello.py` in the workspace with the correct content | FR-001, FR-006, FR-012, FR-025 |
| AC-002 | Given a prompt "Create a Python hello world script and run it", the system creates the file AND executes `python hello.py`, and the response includes stdout containing "Hello World" | FR-019, FR-020, FR-025 |
| AC-003 | Given a prompt that requires reading an existing file, the system reads the file and includes its contents in the agent's context | FR-031, FR-033 |
| AC-004 | The API response includes the generated plan as a list of steps with descriptions | FR-007, FR-011 |
| AC-005 | The API response includes per-step execution status (`completed` / `failed`) and tool output | FR-043, FR-044 |
| AC-006 | The overall response status is `completed` when all steps succeed, `partial` when some fail, and `failed` when the planner itself fails | FR-043 |

### 10.2 Tool Safety

| ID | Criteria | Validates |
|----|----------|-----------|
| AC-007 | Given a file path like `../../etc/passwd`, the filesystem tool rejects the operation and returns an error in the `ToolResult` | FR-028, NFR-010 |
| AC-008 | Given a file path like `../../../etc/passwd`, the file reader tool rejects the operation and returns an error | FR-032, NFR-010 |
| AC-009 | Given a terminal command that runs longer than the timeout, the terminal tool kills the process and returns a timeout error | FR-021 |
| AC-010 | All tool operations use the workspace directory as the root — no operation writes or reads outside it | FR-022, FR-028, FR-032, NFR-011 |

### 10.3 Error Handling

| ID | Criteria | Validates |
|----|----------|-----------|
| AC-011 | If the LLM returns an unparseable plan, the system retries up to 3 times before returning a structured error | FR-010 |
| AC-012 | If a tool execution fails, the executor retries the step up to 3 times with LLM-guided recovery | FR-015 |
| AC-013 | If total tool invocations exceed 50, the agent stops and returns a `partial` result with the steps completed so far | FR-017 |
| AC-014 | If an LLM API call fails (network error, rate limit), the provider retries with exponential backoff before surfacing the error | FR-041 |
| AC-015 | The API never returns a 500 error with a raw stack trace. All errors are wrapped in a structured JSON response | NFR-013 |

### 10.4 API Contract

| ID | Criteria | Validates |
|----|----------|-----------|
| AC-016 | `POST /api/v1/agent/run` with `{"prompt": "..."}` returns a 200 response with a structured result body | FR-001, FR-043 |
| AC-017 | `POST /api/v1/agent/run` with an empty prompt returns a 422 validation error | FR-004 |
| AC-018 | `POST /api/v1/agent/run` with an invalid `workspace_dir` returns a 422 validation error | FR-005 |
| AC-019 | `GET /api/v1/health` returns `{"status": "healthy", "version": "0.1.0"}` | Existing functionality |
| AC-020 | Swagger UI is accessible at `/docs` in development mode | US-012 |

### 10.5 Observability

| ID | Criteria | Validates |
|----|----------|-----------|
| AC-021 | Structured log output includes entries for: agent start, plan generated, step started, tool invoked, step completed, agent completed | NFR-014, NFR-015, NFR-016 |
| AC-022 | LLM log entries include model name, prompt length, response length, and latency in milliseconds | NFR-014 |
| AC-023 | The Gemini API key does not appear in any log output or API response | NFR-012 |

---

## 11. Success Metrics

### 11.1 Phase 1 Completion Criteria

| Metric | Target | Measurement |
|--------|--------|-------------|
| **Core loop functional** | The system successfully generates and executes a plan for at least 5 different prompt types | Manual testing with representative prompts |
| **Tool reliability** | Each tool (Terminal, FileSystem, FileReader) passes ≥ 10 unit tests covering normal and edge cases | `pytest --cov` |
| **Test coverage** | ≥ 80% line coverage on all new Phase 1 code | `pytest-cov` report |
| **API contract stable** | All 20 acceptance criteria pass | Automated test suite |
| **Zero critical bugs** | No workspace escape, no infinite loops, no unhandled crashes | Security review + test suite |

### 11.2 Quality Indicators

| Indicator | Target |
|-----------|--------|
| Ruff lint errors | 0 |
| Black format changes | 0 |
| Tests passing | 100% |
| Average agent run time (simple prompt) | < 60 seconds |
| Average agent run time (moderate prompt) | < 3 minutes |

### 11.3 Representative Test Prompts

These prompts should produce correct results by the end of Phase 1:

| # | Prompt | Expected Outcome |
|---|--------|-----------------|
| 1 | "Create a Python file that prints Hello World" | `hello.py` exists with correct content |
| 2 | "Create a Python calculator with add, subtract, multiply, divide functions" | `calculator.py` exists with 4 functions |
| 3 | "Create an HTML page with a heading that says Welcome" | `index.html` exists with valid HTML |
| 4 | "Create a Node.js Express server with a /health endpoint, then install dependencies" | `index.js` + `package.json` exist, `npm install` executed |
| 5 | "Read the file README.md and create a summary in summary.txt" | `summary.txt` exists with summarised content |

---

## 12. Risks

| ID | Risk | Probability | Impact | Mitigation |
|----|------|:-----------:|:------:|------------|
| R-001 | **Gemini generates non-functional plans** — the LLM produces plans with missing steps, wrong tool choices, or hallucinated commands | High | High | Iterative prompt engineering. Structured output (JSON mode). Retry on parse failure. Manual evaluation against test prompts. |
| R-002 | **Context window overflow** — complex prompts with multiple files exceed the LLM's context limit | Medium | High | Truncate large file contents. Summarise tool outputs before feeding back. Limit files included in context. |
| R-003 | **Unsafe terminal commands** — the LLM generates commands that could damage the host system (e.g., `rm -rf /`) | Low | Critical | Workspace isolation. All commands run in workspace directory. Configurable command blocklist. Per-command timeout. |
| R-004 | **Infinite retry loops** — the agent repeatedly fails on the same step and retries indefinitely | Medium | Medium | Max 3 retries per step. Max 50 total tool invocations per run. Max execution time of 5 minutes. |
| R-005 | **Gemini API rate limiting** — high-frequency LLM calls hit provider rate limits | Medium | Medium | Exponential backoff on 429 responses. Log rate limit events. Configurable delay between calls. |
| R-006 | **Non-deterministic LLM output** — identical prompts produce different plans on different runs | High | Low | Acceptable for Phase 1. Structured output reduces variance. Integration tests verify behaviour patterns rather than exact output. |
| R-007 | **Slow execution for complex prompts** — multi-step plans with many tool calls take too long for synchronous HTTP | Medium | Medium | Configurable timeout. Acceptable for Phase 1. WebSocket streaming is a Phase 2 enhancement. |
| R-008 | **Gemini API key exposure** — the API key leaks through logs or error responses | Low | Critical | Key loaded from environment only. Never logged. Never included in API responses. Pre-commit check for secrets. |

---

## 13. Future Scope

The following features are planned for future phases and are **not part of Phase 1**.

### Phase 2 — Extended Tools & Persistence

| Feature | Description |
|---------|-------------|
| Git tool | Initialize repos, stage files, commit, push |
| Docker sandboxing | Run agent tools inside a container for isolation |
| Workspace manager | Create, list, and clean up workspace directories |
| Memory system | Persist conversation history across requests |
| WebSocket streaming | Stream agent progress to clients in real-time |

### Phase 3 — Multi-Agent & Advanced Features

| Feature | Description |
|---------|-------------|
| Reviewer agent | Automated code review via LLM |
| Debugger agent | Error analysis and fix generation |
| Browser tool | Web research for documentation and examples |
| Multi-agent orchestrator | Coordinate planner, coder, reviewer in a pipeline |
| Multiple LLM providers | OpenAI, Anthropic, local models via the provider-agnostic interface |
| Frontend UI | Web-based interface for prompt submission and progress monitoring |

### Phase 4 — Production Hardening

| Feature | Description |
|---------|-------------|
| Authentication & authorization | API keys, OAuth, role-based access |
| Cost tracking & token budgets | Per-run and per-user token usage limits |
| Run history & analytics | Persistent storage of execution results |
| Plugin system | Dynamic registration of third-party tools |
| CI/CD integration | Trigger agent runs from GitHub Actions, GitLab CI |

---

## 14. Milestones

### Phase 1 Delivery Timeline

```mermaid
gantt
    title Phase 1 — AutoDev AI Milestones
    dateFormat  YYYY-MM-DD
    axisFormat  %b %d

    section Foundation
    Domain Models & Protocols        :m1, 2026-07-29, 2d
    Prompt Templates                 :m2, after m1, 1d

    section Tools
    Terminal Tool                    :m3, after m2, 2d
    FileSystem Tool                  :m4, after m2, 2d
    FileReader Tool                  :m5, after m2, 1d
    Tool Tests                       :m6, after m5, 2d

    section LLM
    BaseLLMProvider Protocol         :m7, after m1, 1d
    Gemini Provider                  :m8, after m7, 2d
    Gemini Provider Tests            :m9, after m8, 1d

    section Agents
    Planner Agent                    :m10, after m6, 3d
    Executor Agent                   :m11, after m10, 3d
    Agent Tests                      :m12, after m11, 2d

    section API
    Agent Endpoint & Schemas         :m13, after m12, 2d
    API Integration Tests            :m14, after m13, 1d

    section Verification
    End-to-End Testing               :m15, after m14, 2d
    Documentation Update             :m16, after m15, 1d
    Phase 1 Complete                 :milestone, after m16, 0d
```

### Milestone Descriptions

| # | Milestone | Deliverables | Exit Criteria |
|---|-----------|-------------|---------------|
| M1 | Domain models & protocols | `BaseTool`, `ToolResult`, `PlanStep`, `BaseLLMProvider` | Models defined, type-checked, importable |
| M2 | Prompt templates | Planner system prompt, coder system prompt | Prompts render correctly with variable substitution |
| M3 | Terminal tool | `services/tools/terminal.py` | Executes commands, captures output, enforces timeout, workspace-restricted |
| M4 | FileSystem tool | `services/tools/filesystem.py` | Creates/modifies files, creates directories, workspace-restricted |
| M5 | FileReader tool | `services/tools/file_reader.py` | Reads files, rejects binary, truncates large files, workspace-restricted |
| M6 | Tool tests | Unit tests for all three tools | ≥ 10 tests per tool, all passing |
| M7 | LLM protocol | `domain/models/llm.py` | Protocol defined, type-checked |
| M8 | Gemini provider | `infrastructure/gemini.py` | Sends prompts, receives responses, handles errors |
| M9 | Gemini tests | Unit tests with mocked API | API key not required for tests |
| M10 | Planner agent | `services/planner.py` | Generates structured plan from prompt via LLM |
| M11 | Executor agent | `services/executor.py` | Executes plan steps using tools, handles errors |
| M12 | Agent tests | Unit tests with mock LLM | Agent loop tested without real API calls |
| M13 | Agent API endpoint | `POST /api/v1/agent/run` | Accepts prompt, returns structured result |
| M14 | API integration tests | End-to-end API tests | Request → Agent → Tools → Response verified |
| M15 | End-to-end testing | 5 representative prompts tested | All 5 produce correct results |
| M16 | Documentation | Updated README, API docs | Swagger docs accurate, README reflects Phase 1 capabilities |

---

*This PRD is a living document. It will be updated as implementation progresses and requirements are refined based on testing and feedback.*
