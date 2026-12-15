# DevPilot AI

**Autonomous Software Engineering Assistant**

DevPilot AI helps developers understand GitHub repositories, investigate bugs,
identify root causes with code evidence, propose fixes, generate unit tests,
and execute those tests in isolated environments.

The repository contains the Phase 1 service wiring and health checks plus
**Phase 3 (Part 1): Repository Ingestion, File Discovery & Code Parsing**.
Part 1 ingests public GitHub repositories securely into isolated temporary
workspaces, discovers supported source files, and produces structured
tree-sitter parsing metadata for Java, Python, JavaScript, and TypeScript.
Chunking, embeddings, pgvector, RAG, agents, and full authentication are not
part of Part 1.

## Architecture

```
React Frontend (5173)
        |
        | HTTP  (VITE_API_BASE_URL)
        v
Spring Boot Backend (8080)
        |
        | HTTP  (AI_ENGINE_BASE_URL)
        v
Python FastAPI AI Engine (8000)
```

## Technology stack

| Layer      | Technologies |
|------------|--------------|
| Frontend   | React 19, TypeScript, Vite, Tailwind CSS, React Router, Axios, ESLint |
| Backend    | Java 21, Spring Boot 3.5, Maven, Spring Web, Validation, Data JPA, PostgreSQL driver, Actuator |
| AI Engine  | Python 3.11+, FastAPI, Uvicorn, Pydantic, pydantic-settings, python-dotenv, HTTPX, pytest |
| Planned    | PostgreSQL + pgvector, Redis, Docker |

## Folder structure

```
DEVPilot-AI/
├── frontend/                React + TypeScript + Vite application
│   ├── src/
│   │   ├── components/      Reusable UI components
│   │   ├── pages/           Route pages (home, health, 404)
│   │   ├── layouts/         Application shell
│   │   ├── services/        Centralized Axios API layer
│   │   ├── hooks/           Reusable React hooks
│   │   ├── types/           TypeScript contracts
│   │   ├── utils/           Shared helpers
│   │   ├── assets/          Static assets
│   │   ├── App.tsx          Router configuration
│   │   └── main.tsx         Application entry point
│   └── .env.example
├── backend/                 Spring Boot Maven application
│   ├── src/main/java/com/devpilot/
│   │   ├── config/          CORS, HTTP client, AI engine properties
│   │   ├── controller/      REST controllers
│   │   ├── service/         Application services
│   │   ├── repository/      JPA repositories (empty in Phase 1)
│   │   ├── entity/          JPA entities (empty in Phase 1)
│   │   ├── dto/             Request/response records
│   │   ├── exception/       Global exception handling
│   │   └── DevPilotApplication.java
│   ├── src/main/resources/application.yml
│   ├── src/test/            Unit and context tests
│   └── .env.example
├── ai-engine/               FastAPI service
│   ├── app/
│   │   ├── api/             Routes and router composition
│   │   ├── core/            Settings, logging, exceptions
│   │   ├── schemas/         Pydantic models
│   │   ├── services/        Reusable HTTPX communication client
│   │   ├── utils/           Shared helpers
│   │   └── main.py          Application factory and entry point
│   ├── tests/               Pytest suite
│   ├── requirements.txt
│   └── .env.example
├── docs/                    Requirements and design documents
├── .gitignore
└── README.md
```

## Prerequisites

- **Node.js** 20.19+ (or 22.13+/24+) and npm
- **Java 21** (JDK) and **Maven** 3.9+
- **Python 3.11+**
- **PostgreSQL** 16+ (optional in Phase 1; no database is used yet)

Verify:

```bash
node --version
npm --version
java -version
mvn --version
python3.11 --version
```

> The backend is compiled and tested with Java 21. If your system default JDK
> is newer, point `JAVA_HOME` at a JDK 21 installation before running Maven.

## Installation

### 1. Frontend

```bash
cd frontend
npm install
cp .env.example .env
```

### 2. Backend

```bash
cd backend
cp .env.example .env   # optional reference; export variables or use your IDE
mvn clean package
```

Spring Boot does not read `.env` files automatically. Use your shell, an IDE
run configuration, or a tool such as `direnv` to export the variables. Safe
defaults are already configured in `application.yml`.

### 3. AI Engine

```bash
cd ai-engine
python3.11 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

## Running the services

Run each service in its own terminal.

**AI Engine (8000)**

```bash
cd ai-engine
source .venv/bin/activate
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

**Backend (8080)**

```bash
cd backend
export JAVA_HOME=/path/to/jdk-21
mvn spring-boot:run
```

**Frontend (5173)**

```bash
cd frontend
npm run dev
```

## Service URLs

| Service           | URL |
|-------------------|-----|
| Frontend          | http://localhost:5173 |
| Backend API       | http://localhost:8080/api/v1 |
| Backend Actuator  | http://localhost:8080/actuator/health |
| AI Engine         | http://localhost:8000 |
| AI Engine docs    | http://localhost:8000/docs |

## Health endpoints

| Endpoint | Expected response |
|----------|-------------------|
| `GET /api/v1/health` | `{"status":"UP","service":"devpilot-backend"}` |
| `GET /api/v1/health/ai-engine` | AI engine reachability, latency, and error details reported by the backend |
| `GET /health` (AI engine) | `{"status":"UP","service":"devpilot-ai-engine"}` |
| `GET /api/v1/info` (AI engine) | `{"service":"DevPilot AI Engine","version":"1.0.0","status":"running"}` |

The AI engine check never fails the backend request: when the engine is down,
the endpoint returns HTTP 200 with `status: "DOWN"` and a meaningful `error`
message. Outbound calls use configurable connect and read timeouts.

## Repository ingestion endpoints

Frontend-facing routes are exposed by Spring Boot (ownership validated) and
mirror the internal FastAPI routes, which require `X-Internal-Api-Key`:

| Method | Path | Description |
|--------|------|-------------|
| `POST` | `/api/v1/repositories/{repositoryId}/ingest` | Start background ingestion (202) |
| `GET` | `/api/v1/repositories/{repositoryId}/ingestion-status` | Ingestion status/progress |
| `GET` | `/api/v1/repositories/{repositoryId}/files` | Discovered files |
| `GET` | `/api/v1/repositories/{repositoryId}/parsed-files` | Structured parsing results |

See:
- [Repository Ingestion](docs/REPOSITORY_INGESTION.md)
- [File Discovery](docs/FILE_DISCOVERY.md)
- [Code Parsing](docs/CODE_PARSING.md)

## Environment variables

Each service ships a committed `.env.example`; real `.env` files are ignored by
Git.

### Frontend

| Variable | Default | Purpose |
|----------|---------|---------|
| `VITE_API_BASE_URL` | `http://localhost:8080/api/v1` | Backend API base URL |

### Backend

| Variable | Default | Purpose |
|----------|---------|---------|
| `SERVER_PORT` | `8080` | HTTP port |
| `CORS_ALLOWED_ORIGINS` | `http://localhost:5173` | Allowed browser origins |
| `AI_ENGINE_BASE_URL` | `http://localhost:8000` | AI engine base URL |
| `AI_ENGINE_CONNECT_TIMEOUT` | `2s` | Connect timeout |
| `AI_ENGINE_READ_TIMEOUT` | `15s` | Read timeout |
| `AI_ENGINE_INTERNAL_API_KEY` | `change-me-in-development` | Shared key sent to the AI engine |
| `DB_URL` | `jdbc:postgresql://localhost:5432/devpilot` | PostgreSQL JDBC URL |
| `DB_USERNAME` | `devpilot` | Database user |
| `DB_PASSWORD` | `devpilot` | Database password (override locally) |

### AI Engine

| Variable | Default | Purpose |
|----------|---------|---------|
| `APP_NAME` | `DevPilot AI Engine` | Service name |
| `APP_VERSION` | `1.0.0` | Service version |
| `ENVIRONMENT` | `development` | Logging / reload mode |
| `HOST` | `0.0.0.0` | Bind host |
| `PORT` | `8000` | HTTP port |
| `CORS_ORIGINS` | `http://localhost:5173,http://localhost:8080` | Allowed origins |
| `HTTP_TIMEOUT_SECONDS` | `10` | Outbound HTTP timeout |
| `INTERNAL_API_KEY` | `change-me-in-development` | Protects internal repository APIs |
| `DATA_DIR` | `./data` | Persisted ingestion metadata root |
| `WORKSPACE_DIR` | system temp | Isolated clone workspace root |
| `MAX_REPOSITORY_SIZE_BYTES` | `104857600` | Repository size limit |
| `MAX_FILES` | `5000` | Maximum non-excluded file candidates |
| `MAX_FILE_SIZE_BYTES` | `1048576` | Per-file size limit |
| `CLONE_TIMEOUT_SECONDS` | `120` | Git clone timeout |
| `GITHUB_TOKEN` | unset | Optional token for future private repository support (never logged) |

## Testing and verification

```bash
# Frontend: type-check + production build, then lint
cd frontend && npm run build && npm run lint

# Backend: unit tests and package
cd backend && mvn test

# AI engine: test suite
cd ai-engine && source .venv/bin/activate && pytest
```

## Notes for Phase 1

- PostgreSQL is configured but not required to start the backend. Hikari is
  configured not to fail startup, Hibernate does not open a connection at boot,
  and the database health indicator is disabled until persistence work begins.
- Tests use an in-memory H2 database; no external database is needed.
- The AI engine exposes a reusable `HttpServiceClient` (HTTPX) for future
  service-to-service calls. No LLM, embeddings, RAG, LangChain, LangGraph, or
  agent code is included yet.
- Never commit real `.env` files, API keys, or credentials.

## Notes for Phase 3 Part 1

- Repository ingestion runs in a background thread; no HTTP connection is held
  open for the full clone/parse operation.
- Git is invoked with argument lists (no shell), with protocol/redirect/prompt
  hardening, shallow single-branch clone, timeout, and workspace cleanup.
- Repository ownership validation fails closed; the future authentication
  filter must provide the user identity (`devpilot.userId` request attribute or
  a `Principal`) and populate the ownership registry.
- Chunking, embeddings, pgvector, RAG, and AI agents are intentionally not
  implemented in Part 1.

## Documentation

- [Software Requirements Specification](docs/SRS.md)
- [Repository Ingestion](docs/REPOSITORY_INGESTION.md)
- [File Discovery](docs/FILE_DISCOVERY.md)
- [Code Parsing](docs/CODE_PARSING.md)
