# Repository Ingestion

This document describes Phase 3 (Part 1) repository ingestion in DevPilot AI.
Part 1 covers secure ingestion, file discovery, and AST-based source parsing.
Chunking, embeddings, pgvector storage, and RAG are intentionally out of scope
for Part 1 and belong to Part 2.

## Architecture

```
GitHub Repository (public; private-ready design)
        |
        v
Spring Boot Backend (8080)  -- owns frontend API, auth, ownership validation
        |  X-Internal-Api-Key
        v
Python FastAPI AI Engine (8000)
        |
        +--> Secure git clone into isolated temporary workspace
        +--> File discovery + language detection
        +--> Tree-sitter source parsing
        v
Persisted structured metadata (JSON under DATA_DIR/repositories/<id>)
```

### Spring Boot role

- Exposes frontend-facing endpoints under `/api/v1/repositories/{repositoryId}`.
- Validates repository ownership before every AI engine call.
- Validates repository ids, GitHub URLs, and branch names.
- Sends the shared secret `X-Internal-Api-Key` when calling the AI engine.
- Maps AI engine errors and communication failures to safe API responses.

Ownership is fail-closed. `RepositoryOwnershipService` resolves the current
user from `CurrentUserProvider` (request attribute `devpilot.userId` set by the
authentication filter, or a standard `Principal`) and checks
`RepositoryOwnershipRegistry`. No authenticated user or no matching ownership
record returns HTTP 403. The repository-connection workflow or a JPA-backed
repository should replace/populate the registry; no authentication is bypassed
or invented by this phase.

### AI Engine role

- `app/api/routes/repositories.py` exposes internal APIs protected by
  `X-Internal-Api-Key` (constant-time comparison).
- `app/services/ingestion.py` runs the ingestion pipeline in a daemon
  background thread and persists state/progress after each major stage.
- `app/services/discovery.py` walks the cloned workspace.
- `app/services/parsing/` parses Java, Python, JavaScript, TypeScript/TSX.
- `app/services/store.py` atomically writes JSON metadata files.

No repository code is executed. Git is only used to clone and inspect a commit.

## API

All AI engine repository routes require:

```http
X-Internal-Api-Key: <INTERNAL_API_KEY>
```

### Start ingestion

`POST /api/v1/repositories/{repository_id}/ingest` — HTTP 202

```json
{
  "repositoryUrl": "https://github.com/octocat/Hello-World",
  "branch": "main"
}
```

Response:

```json
{
  "repositoryId": "repo-123",
  "status": "QUEUED",
  "message": "Ingestion queued"
}
```

Ingestion runs in the background; the HTTP request returns immediately. A
second start while a job is `QUEUED` or `RUNNING` returns HTTP 409. Starting
again after `COMPLETED`/`FAILED` resets prior results.

### Ingestion status

`GET /api/v1/repositories/{repository_id}/ingestion-status` — HTTP 200

```json
{
  "repositoryId": "repo-123",
  "repositoryUrl": "https://github.com/octocat/Hello-World.git",
  "branch": "main",
  "commitSha": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
  "status": "COMPLETED",
  "stage": "COMPLETED",
  "progressPercent": 100,
  "message": "Repository ingestion completed",
  "error": null,
  "createdAt": "2026-12-15T10:00:00+00:00",
  "startedAt": "2026-12-15T10:00:01+00:00",
  "completedAt": "2026-12-15T10:00:05+00:00",
  "stats": {
    "filesDiscovered": 7,
    "filesParsed": 5,
    "filesUnsupported": 2,
    "filesFailed": 0,
    "filesSkipped": 4,
    "totalBytes": 1024
  }
}
```

Statuses: `QUEUED`, `RUNNING`, `COMPLETED`, `FAILED`, `CANCELLED`.
Stages: `QUEUED`, `CLONING`, `DISCOVERING`, `PARSING`, `COMPLETED`, `FAILED`.
Unknown repository ids return HTTP 404.

### Discovered files

`GET /api/v1/repositories/{repository_id}/files`

Returns `repositoryId` and `files[]` with `filePath`, `extension`, `language`,
`sizeBytes`, `contentHash`, and `processingStatus` (`PENDING`, `PARSED`,
`UNSUPPORTED`, `FAILED`).

### Parsed files

`GET /api/v1/repositories/{repository_id}/parsed-files`

Returns `repositoryId` and structured `files[]` including `package`,
`moduleName`, `imports`, `exports`, `symbols`, `processingStatus`,
`contentHash`, `sizeBytes`, `lineCount`, and `error`. See
[CODE_PARSING.md](CODE_PARSING.md) for symbol structure.

Frontend-facing Spring Boot routes mirror these paths:

- `POST /api/v1/repositories/{repositoryId}/ingest`
- `GET /api/v1/repositories/{repositoryId}/ingestion-status`
- `GET /api/v1/repositories/{repositoryId}/files`
- `GET /api/v1/repositories/{repositoryId}/parsed-files`

## Setup and configuration

AI engine variables (`.env.example`):

| Variable | Default | Purpose |
|---|---|---|
| `INTERNAL_API_KEY` | `change-me-in-development` | Shared key with Spring Boot |
| `DATA_DIR` | `./data` | Persisted ingestion metadata root |
| `WORKSPACE_DIR` | system temp | Isolated clone workspace root |
| `KEEP_WORKSPACES` | `false` | Keep clones for debugging (never in production) |
| `MAX_REPOSITORY_SIZE_BYTES` | `104857600` (100 MB) | Repository size limit |
| `MAX_FILES` | `5000` | Maximum non-excluded file candidates |
| `MAX_FILE_SIZE_BYTES` | `1048576` (1 MB) | Per-file limit; larger files are skipped |
| `CLONE_TIMEOUT_SECONDS` | `120` | Git clone/rev-parse timeout |
| `GITHUB_TOKEN` | unset | Optional token for future private repository support |

Backend variables:

| Variable | Default | Purpose |
|---|---|---|
| `AI_ENGINE_BASE_URL` | `http://localhost:8000` | AI engine base URL |
| `AI_ENGINE_CONNECT_TIMEOUT` | `2s` | Connect timeout |
| `AI_ENGINE_READ_TIMEOUT` | `15s` | Read timeout |
| `AI_ENGINE_INTERNAL_API_KEY` | `change-me-in-development` | Must match AI engine `INTERNAL_API_KEY` |

Run the services as described in the root `README.md`. The AI engine requires
`git` on `PATH` and `pip install -r ai-engine/requirements.txt` (including the
tree-sitter packages).

## Security decisions

- **GitHub URL allowlist (SSRF prevention):** only
  `https://github.com/<owner>/<repo>` (optional `.git`) is accepted. Non-HTTPS,
  SSH/SCP, `file://`, localhost, IP literals, alternate hosts, ports, userinfo,
  query strings, fragments, and extra path segments are rejected.
- **No shell:** git is invoked with an argument list via `subprocess.run`, never
  `shell=True`.
- **Hardened git clone:** shallow (`--depth 1`), single-branch, branch-pinned
  clone into a unique `tempfile.mkdtemp` directory. File/SSH/git/ext protocols
  are disabled, redirects are disabled, hooks path is disabled, prompts are
  disabled (`GIT_TERMINAL_PROMPT=0`, `GIT_ASKPASS=/bin/false`), and LFS smudge
  is skipped so repository content is not executed. Submodules are never
  initialized.
- **Private repository readiness:** an optional `GITHUB_TOKEN` is supplied to
  git through environment-based configuration (`http.https://github.com/
  .extraheader`), never in URLs, argv, metadata, or logs. It is not logged or
  persisted; ingestion metadata contains only the normalized repository URL.
- **Path traversal:** repository ids are restricted to
  `[A-Za-z0-9][A-Za-z0-9_-]{0,99}` before becoming directory names. Discovery
  never follows symlinks, resolves each file, and verifies it stays inside the
  workspace root. Stored paths are relative POSIX paths.
- **Limits:** repository size and file count are enforced during discovery;
  oversized repositories transition to `FAILED` with HTTP-413-style limit
  errors (discovery also raises `RepositoryLimitExceededError` directly).
- **Status/error handling:** invalid URLs/IPs, invalid branch names, invalid
  repository ids, unavailable repositories, clone timeouts, invalid branches,
  oversized repositories, and concurrent ingestion all produce stable error
  envelopes.
- **Cleanup:** temporary workspaces are removed in a `finally` block after
  every ingestion (unless `KEEP_WORKSPACES=true`).
- **No code execution:** no scripts, build tools, dependency installers, or
  repository binaries are executed. Parsing reads UTF-8 text only.
- **Internal endpoints:** AI engine repository endpoints require the shared
  internal API key; the backend never exposes that key to the frontend.

## Testing

`ai-engine/tests/` uses static fixtures under `tests/fixtures/sample_repo` and
monkeypatched clone functions, so tests do not require live GitHub access.
Coverage includes valid/invalid URLs, unavailable repositories, invalid
branches, path traversal/symlinks, oversized repositories, discovery and
exclusions, parsing and line accuracy, parsing failures, background/conflict
behavior, internal-key protection, and cleanup.

```bash
cd ai-engine && source .venv/bin/activate && pytest
cd backend && mvn test
```

## Out of scope for Part 1

- Chunking, embeddings, pgvector/vector storage, RAG.
- Persistent PostgreSQL schema / JPA repository ownership storage (the current
  backend ownership registry is in-memory and fail-closed).
- Full authentication implementation (the ownership service consumes the
  existing/future authentication filter's user identity).
- GitHub App/OAuth token exchange and webhook auto-reindexing.
