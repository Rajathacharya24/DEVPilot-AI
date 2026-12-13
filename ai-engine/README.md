# DevPilot AI Engine

FastAPI service that will host the AI capabilities of DevPilot AI. In Phase 1
it only exposes health and metadata endpoints plus a reusable outbound HTTP
client. No LLM, embedding, RAG, or agent logic is implemented yet.

## Requirements

- Python 3.11+
- `pip`

## Setup

```bash
cd ai-engine
python3.11 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

## Run

```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Or:

```bash
python -m app.main
```

Interactive API docs: <http://localhost:8000/docs>

## Tests

```bash
pytest
```

## Endpoints

| Method | Path          | Description               |
|--------|---------------|---------------------------|
| GET    | `/health`     | Service health            |
| GET    | `/api/v1/info`| Service name and version  |

## Layout

```
app/
  api/        HTTP routes and router composition
  core/       Settings, logging, exception handling
  schemas/    Pydantic models
  services/   Reusable integrations (HTTPX client)
  utils/      Shared helpers
  main.py     FastAPI application factory
tests/        Pytest suite
```
