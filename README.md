# AutoDev AI

> Production-grade AI development platform.

---

## Tech Stack

| Layer         | Technology                     |
|---------------|--------------------------------|
| Language      | Python 3.12                    |
| Framework     | FastAPI                        |
| Package Mgr   | uv                             |
| Linting       | Ruff                           |
| Formatting    | Black                          |
| Testing       | Pytest + pytest-asyncio + httpx |
| Config        | pydantic-settings + .env       |
| Type Checking | MyPy (strict)                  |

## Architecture

```
src/autodev/
├── core/              # Cross-cutting concerns
│   ├── config.py      # Environment-driven settings
│   ├── logging.py     # Structured logging setup
│   └── exceptions.py  # Base exception classes
├── api/               # Interface adapters  (FastAPI routers, schemas)
│   └── v1/            # Version-namespaced endpoints
├── domain/            # Enterprise business rules  (entities, value objects)
│   ├── models/        # Domain entities
│   └── repositories/  # Abstract port interfaces
├── services/          # Application use-cases
├── infrastructure/    # Frameworks & drivers  (DB, cache, external APIs)
├── prompts/           # Prompt templates for AI agents
├── app.py             # Application factory
├── main.py            # Uvicorn ASGI target
└── __main__.py        # `python -m autodev` runner
```

## Quick Start

### Prerequisites

- **Python 3.12+**
- **[uv](https://docs.astral.sh/uv/)** — fast Python package manager

### 1. Clone & enter the project

```bash
git clone <repo-url> autodev-ai
cd autodev-ai
```

### 2. Create the virtual environment & install dependencies

```bash
uv venv
uv pip install -e ".[dev]"
```

### 3. Copy the environment template

```bash
cp .env.example .env
```

### 4. Run the development server

```bash
uv run uvicorn autodev.main:app --reload
# or
uv run python -m autodev
```

The API docs will be available at **http://localhost:8000/docs**.

### 5. Run the test suite

```bash
uv run pytest
```

### 6. Run linters & formatter

```bash
uv run ruff check src/ tests/       # lint
uv run ruff check src/ tests/ --fix  # lint + auto-fix
uv run black src/ tests/             # format
uv run mypy src/                     # type-check
```

## API Endpoints

| Method | Path               | Description         |
|--------|--------------------|---------------------|
| GET    | `/api/v1/health`   | Service health check |
| GET    | `/docs`            | Swagger UI (dev only)|
| GET    | `/redoc`           | ReDoc (dev only)     |

## Project Conventions

- **Clean Architecture** — dependency arrows always point inward.
- **SOLID** — each module has a single responsibility; domain depends on abstractions, not concretions.
- **Application factory** — `create_app()` enables isolated test instances.
- **Versioned API** — all routes live under `/api/v1/`.
- **Typed everywhere** — MyPy strict mode is on by default.

## License

MIT
