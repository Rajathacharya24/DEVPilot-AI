# System Architecture

## DevPilot AI — Autonomous Software Engineering Assistant

| Field | Value |
|---|---|
| Document ID | DP-ARCH-001 |
| Version | 0.1 (Draft for review) |
| Status | **Draft — Activity 2 initial architecture** |
| Phase | Phase 0 — Project Planning / Architecture |
| Last updated | 2026-12-18 |
| Related documents | `docs/SRS.md`, `docs/REPOSITORY_INGESTION.md`, `docs/FILE_DISCOVERY.md`, `docs/CODE_PARSING.md` |
| Planned companion documents | `docs/DATABASE_DESIGN.md`, `docs/API_CONTRACTS.md`, `docs/AI_ENGINEERING_DESIGN.md`, `docs/SECURITY_DESIGN.md` |

### Document status

- **Depends on:** confirmation of proposals `AD-01`…`AD-20` in `docs/SRS.md` §15.
- **Covers:** overall system structure, service boundaries, data flow, AI pipeline
  shape, security architecture, deployment topology, and implementation
  sequence.
- **Does not cover:** final DDL (`DATABASE_DESIGN.md`), request/response
  schemas (`API_CONTRACTS.md`), prompt contents and LangGraph state definitions
  (`AI_ENGINEERING_DESIGN.md`), or the full threat model
  (`SECURITY_DESIGN.md`).

---

## 1. Architectural drivers

The architecture is shaped by the binding requirements in `docs/SRS.md`:

| Driver | Source | Architectural consequence |
|---|---|---|
| Mandated stack: React/TS, Java 21/Spring Boot, Python/FastAPI, LangGraph/LangChain, PostgreSQL + pgvector, Redis, Docker, GitHub | C-01 | Use the mandated technologies as the core; do not introduce alternative core stacks. |
| Achievable by one developer | C-02, NFR-MAINT-001 | **Modular monolith** Spring Boot API + **one** Python AI engine with two process roles (API and worker); no microservice sprawl. |
| Read-only GitHub, no auto-apply | C-04, C-05, SR-040, SR-041 | No write path to GitHub exists in MVP; fixes are validated unified diffs stored and downloaded only. |
| Tenant isolation and source privacy | SR-008, SR-019, SR-022, NFR-SEC-003 | Owner-scoped queries in the backend; restricted DB role for the AI engine; internal API key (mTLS/private network where available); no source logging. |
| Prompt injection and untrusted code | SR-025…SR-039 | CI-style isolation boundary: untrusted content is data, not instructions; code executes only in an ephemeral hardened sandbox with no network/secrets. |
| Reliability under async work | NFR-REL-002/003/007, ER-012…ER-019 | PostgreSQL is the authoritative job store; Redis is an accelerator, never the sole record; idempotent jobs, leases, reaper, dead-letter state. |
| Cost and capacity limits | NFR-COST-001/002, NFR-SCAL-001/002 | Single VM with Docker Compose; hard repository/indexing limits; per-user quotas and concurrency caps checked before AI spend. |
| Grounded AI output | FR-RCA-003/004/005, NFR-AI-002 | Retrieval scoped to an immutable index generation bound to a pinned commit; schema validation, citation resolution, and explicit insufficient-evidence outcome. |
| Observability | NFR-OBS-001…005 | Correlation/trace IDs propagated frontend → API → worker → LLM/sandbox; structured logs, metrics, health/readiness endpoints. |

### 1.1 Confirmed vs proposed decisions

This document assumes the recommendations in `docs/SRS.md` §15. The most
architecturally significant are:

| Proposal | Assumed decision | Architectural impact |
|---|---|---|
| AD-01 | GitHub App with read-only Contents/Metadata permissions | Backend holds installation/access tokens encrypted; no write scopes. |
| AD-02 | Python, Java, TypeScript/JavaScript analysis | Tree-sitter grammars in the AI engine; language-aware chunking. |
| AD-03 | Sandbox execution for Python + Node.js in MVP; Java in v1.1 | Runner images and framework adapters limited to two ecosystems initially. |
| AD-05 | `bge-small-en-v1.5`, 384 dimensions | `vector(384)` columns and HNSW index; model change requires re-embedding. |
| AD-07 / AD-08 | Owner-only projects; 1 project = 1 repository in MVP | Simple ownership model; schema still permits future 1:N repository links and membership. |
| AD-09 | Retention: investigations until deleted; AI usage 90 days; audit 365 days; artifacts 7 days; backups 30 days | Scheduled purge jobs and artifact TTL. |
| AD-11 | Default quotas (20 investigations/month, 3 concurrent, 5 re-index/day, 500k tokens/month) | Quota service and concurrency gates. |
| AD-12 | Single VM + Docker Compose | One deployment unit; no HA/multi-region. |
| AD-15 | Limits: bug input ≤ 32 KB; ≤ 10 files/patch; ≤ 20 test files; repo ≤ 5,000 files / 100 MB / 20,000 chunks | Enforced at ingestion and generation boundaries. |
| AD-19 | Prompts/source not logged by default | Logging policy and redaction middleware. |

If a proposal is rejected, the affected section must be revised before
implementation of that area.

---

## 2. Architecture overview

### 2.1 Principles

1. **Backend is the control plane and system of record.** Authentication,
   authorization, ownership, job state, quotas, audit, and persisted results
   live behind the Spring Boot API and PostgreSQL.
2. **AI engine is a stateless compute plane.** Ingestion, parsing, chunking,
   embedding, retrieval, investigation, patch validation, and test generation
   run in the Python service/workers. Request handling keeps no authoritative
   state in memory.
3. **One database, separated schemas and roles.** PostgreSQL with pgvector is
   the single durable store. The backend owns control-plane tables; the AI
   engine gets a narrowly scoped role over vector/index tables only.
4. **PostgreSQL drives job durability; Redis accelerates it.** Jobs are rows
   in PostgreSQL and claimed with leases. Redis supplies wakeups, rate
   limiting, locks, and short-lived caches, and can be lost without data loss.
5. **Untrusted content never gets authority.** Repository text, user bug input,
   and model output cross validation boundaries; code execution is confined to
   an isolated sandbox with no secrets and no network.
6. **Fail closed and deny by default.** Missing identity, ownership, internal
   key, allowlisted image, or schema validation results in denial or explicit
   failure—never an implicit allow.
7. **Human control is structural.** There is no GitHub write path in MVP, so
   automatic application of AI changes is impossible rather than merely
   discouraged.

### 2.2 System context (C4 Level 1)

```
                           +--------------------------------------+
                           |              Developer               |
                           +------------------+-------------------+
                                              |
                                              | HTTPS (browser)
                                              v
+---------------------+          +----------------------------+          +---------------------+
|  GitHub (read-only) |<-------->|       DevPilot AI          |<-------->|  LLM Provider       |
|  GitHub App / OAuth |  Contents |  Web + API + AI + Sandbox  |  prompts |  (Gemini MVP, behind|
|  Metadata read      |  + Metadata|  PostgreSQL, Redis, Docker |  + output|  provider port)     |
+---------------------+          +-------------+--------------+          +---------------------+
                                              |
                                              | allowlisted registry
                                              | proxy (install phase)
                                              v
                                   +--------------------+
                                   | Package registries |
                                   | (PyPI, npm)        |
                                   +--------------------+
```

- **GitHub** is read-only in MVP (repository contents, metadata, commit SHAs).
- **LLM Provider** receives only the minimum retrieved context required for a
  task; prompts and source are not logged by default.
- **Package registries** are reachable only during the separate, consented
  dependency-install phase of the sandbox through an allowlisted proxy.
- No other external integrations exist in MVP.

### 2.3 Container view (C4 Level 2)

```
+------------------------------ Developer's browser ------------------------------+
|  React 19 + TypeScript + Vite Web App (dev :5173; prod static via reverse proxy) |
|  - Auth, projects, repo connect, progress, evidence viewer, diff/test review     |
+-------------------------------------+--------------------------------------------+
                                      | HTTPS JSON /api/v1 (access token in memory)
                                      v
+-------------------------------------------------------------------------------+ 
|  Reverse Proxy (TLS termination, security headers, static assets, /api route) | 
+------------------+------------------------------------------------------------+
                   | /api/v1
                   v
+-------------------------------------------------------------------------------+
|  Spring Boot Backend  (Java 21, modular monolith, :8080)                      |
|  [auth] [users] [projects] [repositories] [indexing-orchestrator]             |
|  [investigations] [fixes] [tests] [executions] [usage/quota] [admin] [audit]  |
|  Owns: ownership checks, validation, idempotency, jobs/outbox, error envelope |
+----+---------------------------+--------------------------+-------------------+
     | JDBC (control schema)     | internal REST + key      | internal REST + key
     |                           v                          v
     |            +-----------------------------+   +---------------------------+
     |            |  AI Engine API (FastAPI)    |   |  Sandbox Runner (trusted) |
     |            |  :8000 internal             |   |  - validates execution    |
     |            |  - ingestion/discovery/parse|   |  - allowlisted images     |
     |            |  - retrieval orchestration  |   |  - no secrets/no network  |
     |            |  - investigation control    |   |  - limits + cleanup       |
     |            |  - prompt/schema registry   |   +------------+--------------+
     |            +--------------+--------------+                |
     |                           | claims jobs / reports        | Docker API (host)
     |                           v                              v
     |            +-----------------------------+   +---------------------------+
     |            |  AI Worker (Python)         |   |  Ephemeral Sandbox       |
     |            |  - chunk + embed            |   |  Container per test run  |
     |            |  - LangGraph investigation  |   |  non-root, RO rootfs,    |
     |            |  - patch/test generation    |   |  net=none, limits, TTL   |
     |            +--------------+--------------+   +---------------------------+
     |                           |
     v                           v
+------------------------------------------------------+   +-------------------------+
|  PostgreSQL 16 + pgvector                            |   |  Redis                  |
|  - app schema: users, projects, jobs, investigations |   |  - wakeups (Streams)    |
|    fixes, tests, usage, audit, outbox                |   |  - locks / rate limits  |
|  - vectors schema: chunks, embeddings, tsvector GIN  |   |  - progress cache       |
|    HNSW cosine index filtered by repo/generation     |   |  (non-authoritative)    |
+------------------------------------------------------+   +-------------------------+
                           |
                           v
+------------------------------------------------------+
|  Artifact Storage (local encrypted volume, TTL)      |
|  sandbox logs/results bounded and expired            |
+------------------------------------------------------+

+------------------------------------------------------+
|  Observability: structured JSON logs, Prometheus     |
|  metrics, OpenTelemetry traces, health endpoints     |
+------------------------------------------------------+
```

Notes:

- **Dev mode** runs frontend (`5173`), backend (`8080`), and AI engine (`8000`)
  directly, as described in the root `README.md`.
- **Production MVP** runs all services on one VM via Docker Compose
  (see §2.4).
- The **Sandbox Runner** is a separate trusted process on the host. Sandboxes
  never receive the Docker socket or any platform credential.

### 2.4 Deployment topology (MVP)

Single VM, single region, Docker Compose (AD-12):

| Compose service | Image / build | Exposure | Persistent volume |
|---|---|---|---|
| `proxy` | Nginx/Caddy pinned digest | Public 443 (80 → redirect) | TLS certs |
| `web` (static build) | Built from `frontend/` | Internal only; served by proxy | — |
| `backend` | Built from `backend/` | Internal `:8080` | — |
| `ai-api` | Built from `ai-engine/` | Internal `:8000` | — |
| `ai-worker` | Same image, worker entrypoint | None (outbound only) | — |
| `sandbox-runner` | Built from runner code | Internal only | Docker socket (runner only) |
| `postgres` | `pgvector/pgvector` pinned digest | Internal `:5432` | `pgdata` |
| `redis` | Redis pinned digest | Internal `:6379` | `redisdata` (cache only) |
| `artifact-store` | Local encrypted volume | Internal | `artifacts` |

- Only the proxy publishes ports to the host.
- `backend` and `ai-*` communicate over the private Compose network; the
  internal API key is required on every internal request, with mTLS as a
  deployment hardening option.
- Configuration comes from environment variables/secret files, never baked
  into images or committed `.env` files.
- Backups: daily encrypted `pg_dump` plus artifact/volume snapshot; restore
  documented and tested before launch (RPO ≤ 24 h, RTO ≤ 4 h).

---

## 3. Component responsibilities

### 3.1 Web application (`frontend/`)

- React 19 + TypeScript + Vite, React Router, Tailwind CSS, centralized Axios
  service layer.
- Responsibilities: render workflows, optimistic/loading states, progress
  polling with backoff, evidence/citation viewer, diff viewer, test results,
  usage dashboard, admin views (metadata only).
- Access tokens are held in memory only; refresh tokens are cookies managed by
  the backend (`HttpOnly`, `Secure`, `SameSite=Strict`). No token or secret is
  stored in `localStorage`.
- Never receives LLM keys, GitHub credentials, internal API keys, or raw
  database identifiers it is not authorized to see.

### 3.2 Spring Boot backend (`backend/`)

Modular monolith organized package-by-feature. Modules communicate through
in-process service interfaces; cross-module database access goes through the
owning module. Proposed module map:

| Module | Responsibilities |
|---|---|
| `auth` | Registration, email verification, login, access/refresh token rotation and reuse detection, logout/revoke-all, password reset/change, rate limiting, session revocation, security audit events. |
| `users` | Profile, preferences, usage summary, account deletion workflow. |
| `projects` | Project CRUD, ownership, archive/delete cascade, quota/README gating. |
| `repositories` | GitHub App/OAuth flow, repository listing/selection, ownership verification, pinned commit resolution, encrypted credential storage, disconnect/purge, manual re-index. |
| `indexing` | Index generation lifecycle, repository/file limits, ingestion orchestration via AI engine, progress projection, atomic generation activation. |
| `investigations` | Investigation/run creation, validation/redaction, idempotency, lifecycle, cancellation, re-run, history/export, feedback. |
| `ai-results` | Persist schema-validated RCA, fixes, tests; provenance metadata (model, prompt version, retrieval config). |
| `executions` | Test-run orchestration, sandbox spec validation, outcome classification, artifact metadata/TTL. |
| `usage` | LLM call log, token/cost accounting, per-user monthly quotas and concurrency limits. |
| `admin` | User listing/search (metadata only), suspension, quota adjustment, system health view. |
| `audit` | Append-only audit records with actor/action/target/IP/user-agent/correlation ID. |
| `jobs` | Authoritative job table operations, leases, attempts, reaper, dead-letter state, outbox dispatch. |
| `common` | Security config, error envelope/global handler, correlation filter, CORS, health, config properties, internal AI/sandbox clients. |

Key backend behaviors:

- **Authorization:** every query is owner-scoped in the database
  (`WHERE owner_id = :currentUserId`), never by post-fetch filtering. Admin
  endpoints return metadata only. Missing/invalid ownership fails closed
  (404/403).
- **Idempotency:** job-creating endpoints require/accept an
  `Idempotency-Key`; a unique `(user_id, scope, key)` row stores the original
  response and replays it without duplicate work.
- **Transactions:** multi-table state changes (job + investigation, generation
  activation, cascade deletion) are single transactions or use an outbox.
- **Errors:** one envelope `{timestamp, status, code, message, details,
  correlationId, retryable}` (see `docs/SRS.md` §10). Codes are stable;
  messages are safe and actionable.
- **AI engine client:** timeouts, bounded retries with backoff/jitter for
  transient failures, circuit breaker, shared internal key header, and
  correlation/trace propagation.
- **Background coordination:** creates job rows and outbox events in one
  transaction; dispatches wakeups to Redis; a reaper fails or requeues jobs
  whose lease expired.

### 3.3 AI engine (`ai-engine/`)

Python 3.11+ FastAPI application plus worker entrypoint sharing code:

| Component | Responsibilities |
|---|---|
| Internal API (`app/api`) | Internal-only FastAPI routes protected by constant-time `X-Internal-Api-Key` check; validation, request correlation. |
| Ingestion worker (`app/services/ingestion.py`) | Clone pinned commit into isolated temp workspace, discovery, parsing, chunking, redaction, embedding, vector persistence, cleanup. |
| Discovery & parsing (`app/services/discovery.py`, `parsing/`) | Exclusions/limits, language detection, tree-sitter symbols/ranges for Java, Python, JS/TS/TSX, fallback handling. |
| Chunking & embedding | Code-aware chunks (symbol boundaries) with fallback windows; `bge-small-en-v1.5` 384-dim embeddings; per-generation model/config version. |
| Retrieval | Hybrid semantic (pgvector cosine, HNSW) + lexical (Postgres `tsvector`/GIN) with metadata filters (`repository_id`, `generation_id`, language, path), merged with Reciprocal Rank Fusion. |
| Investigation graph (`LangGraph`) | Deterministic state graph: gap analysis → query planning → retrieval → evidence evaluation → hypothesis/RCA drafting → citation validation → structured output (or explicit insufficient-evidence). |
| Guardrails & validators | Prompt-injection neutralization, secret redaction, JSON-schema validation, citation resolution against pinned commit/files, patch applicability/guardrail checks, test syntax validation. |
| LLM provider port | Single interface with a Gemini adapter (MVP) and versioned prompts/config; usage metadata returned for logging. |
| Execution orchestration | Builds sandbox spec (pinned files, patch, tests, command), calls the Sandbox Runner, normalizes outcomes. |

Rules:

- AI engine **does not** own users, sessions, projects, or authorization. It
  only accepts jobs/requests authenticated as internal from the backend and
  scoped to explicit IDs/commit/generation.
- AI engine request handlers are stateless; long-running work runs in workers
  that claim jobs from PostgreSQL and report results through idempotent
  backend callbacks (or a narrowly scoped internal update endpoint).
- Database access uses a dedicated role restricted to the `vectors` schema; it
  cannot read auth data. Alternatively, in a first implementation, index data
  writes can be relayed through the backend if operational simplicity
  outweighs transfer size.
- No repository code is executed during ingestion/parsing. Parsing reads text
  only. Generated tests execute exclusively via the Sandbox Runner.

### 3.4 Sandbox Runner

A trusted host-side component that is the only process with access to the
container runtime API.

- Accepts a validated execution spec from the AI engine/backend over the
  private network with internal authentication.
- Uses allowlisted runner images pinned by digest, matched to Python
  (pytest/unittest) and Node.js (Jest/Vitest) in MVP; Java in v1.1.
- Container profile: non-root UID, read-only root filesystem, writable
  workspace/tmpfs only, no host mounts, no Docker socket, `no-new-privileges`,
  all capabilities dropped, CPU/memory/PID/wall-clock limits, default network
  disabled.
- Optional dependency-install phase runs separately, after explicit user
  consent, through an allowlisted package-registry proxy, with no platform
  secrets present and untrusted build scripts disabled by default.
- Captures exit code, bounded stdout/stderr, parsed per-test results, and
  artifacts; destroys container and workspace after the run.
- Classifies outcomes: `PASSED`, `TEST_FAILED`, `TIMEOUT`, `OOM`,
  `DEPENDENCY_INSTALL_FAILED`, `IMAGE_FAILURE`, `INFRA_FAILURE`, `CANCELLED`.
- Periodically reaps orphaned containers/volumes and expires artifacts
  (default 7 days).

### 3.5 Data stores

| Store | Role | Authoritative? |
|---|---|---|
| PostgreSQL 16 + pgvector | Control-plane data, jobs/outbox, audit, investigations, fixes, tests, usage; `vectors` schema for chunks/embeddings and lexical index | Yes |
| Redis | Job wakeup notifications (Streams), distributed locks, rate-limit counters, progress cache, circuit-breaker state | No |
| Artifact volume | Sandbox logs/reports and exported artifacts, encrypted at rest, TTL-bound | For artifacts until expiry |
| Git/workspace temp | Ephemeral shallow clone of a pinned commit, deleted in `finally` | No |

**Redis degradation:** if Redis is unavailable, job dispatchers fall back to
database polling/claiming, limits fall back to database-backed checks, and
progress is read from the database. No durable state is stored only in Redis.

### 3.6 Observability

- Structured JSON logs with timestamp, level, service, correlation ID, trace
  ID, user ID (hashed/reference only), job ID, and duration. No source code,
  secrets, tokens, or prompts by default (AD-19, SR-052).
- Metrics: request rate/errors/duration, queue depth, job success/failure and
  stage latency, retries, dead-letter count, LLM latency/tokens/cost/error
  rate, retrieval timings, sandbox outcomes, quota rejections.
- Traces and correlation IDs propagate: browser → backend → AI API/worker →
  LLM/sandbox, including async job links.
- Every service exposes liveness/readiness health endpoints; the root README's
  existing health endpoints remain valid.
- Alerts: error-rate spike, queue backlog, stuck/reaped jobs, LLM failures,
  sandbox failures/orphans, quota abuse, audit write failures.

---

## 4. Key data flows

### 4.1 Connect and index a repository (UC-02)

```
User -> Web: create project, connect repo (GitHub App read-only)
Web -> Backend: POST /api/v1/projects/{id}/repositories (idempotency key)
Backend -> GitHub: verify access, resolve branch -> commit SHA
Backend -> DB: persist repository, encrypted credential ref, index_generation(QUEUED), job + outbox
Backend -> Redis: wake worker (best effort)
Backend -> Web: 202 Accepted with repository/index status

Worker -> DB: claim ingestion job (lease, attempt++)
Worker -> GitHub: shallow, single-branch clone at pinned commit into temp dir
Worker: discovery (limits, exclusions, no symlinks) -> parse (tree-sitter)
Worker: hidden/source secret redaction
Worker -> Embedding: 384-dim vectors per code-aware chunk
Worker -> DB (vectors): chunks + embeddings + tsvector for generation
Worker -> Backend (internal, idempotent): report stats/progress/result
Worker: delete temp workspace (finally)
Backend -> DB transaction: mark generation ACTIVE, previous generation inactive
Backend -> Web: polled status COMPLETED with language/framework detection
```

- A generation is immutable once ACTIVE. Re-index creates a new generation; the
  old generation stays active until the new one succeeds (FR-IDX-007).
- Oversized repositories are rejected with actionable limits before embedding.
- Failures record stage, error code, retryability, and attempt count; no
  partial generation becomes active.

### 4.2 Investigate a bug and produce a grounded RCA (UC-03)

```
User -> Web: submit error/stack trace/description
Web -> Backend: POST /api/v1/projects/{id}/investigations (Idempotency-Key)
Backend: validate size/format (<= 32 KB), redact secrets
Backend -> DB tx: investigation + run (QUEUED) + job + outbox; quota check
Backend -> Web: 202 Accepted (investigation id, run id)

Worker -> DB: claim investigation job; lease/heartbeat; check cancellation
Worker: RETRIEVING
  - query planning (error symbols, paths, stack frames)
  - hybrid retrieval scoped to repository + ACTIVE generation + pinned commit
  - top-k chunks only, redacted, delimited as untrusted data
Worker: ANALYZING (LangGraph multi-step)
  - evaluate evidence sufficiency -> explicit insufficient-evidence path
  - form hypotheses/RCA with reasoning steps and alternatives
  - schema-validate output; resolve every citation against pinned commit/file/lines
  - invalid citations dropped/rejected; at most one bounded repair attempt
Worker -> Backend: schema-valid result + usage metadata
Backend -> DB tx: persist RCA, citations, usage log, audit; mark run COMPLETED
Web: polls progress (first update <= 5 s); renders evidence with clickable citations
```

- Cancellation is checked at stage boundaries; no further LLM calls occur
  after cancellation is observed.
- LLM failure: bounded retries with backoff, then clear retryable `FAILED`
  state; never fabricated output.
- Every RCA claim visible in the UI is backed by citations that resolve in the
  pinned commit; the system never displays an unresolved citation as valid.

### 4.3 Generate a fix proposal (UC-05)

1. User requests a fix for a completed RCA.
2. Worker reuses the run's retrieved evidence and RCA, generates a unified diff
   against the pinned commit, limited to justified files (≤ 10 files).
3. Validation pipeline:
   - JSON schema validation (diff + explanation + risk notes + rollback).
   - Guardrails: no introduced secrets, no suspicious network calls, no new
     dependencies without explicit disclosure.
   - `git apply --check` (or equivalent) against the pinned commit in a
     temporary checkout; retry at most once on failure.
4. Backend persists the fix proposal with provenance (model, prompt version,
   retrieval config, commit, generation).
5. User views/downloads the `.patch`. **No branch, commit, push, or PR is
   created.** There is no apply endpoint in MVP.

### 4.4 Generate and execute tests in the sandbox (UC-06)

```
User -> Backend: request tests and/or execution (consent for dependency install if needed)
Worker: detect framework/command (Python pytest/unittest; Node Jest/Vitest)
Worker: generate additive test files (<= 20 files), no edits to existing tests
Worker: syntax validation of generated tests
Worker -> Sandbox Runner: execution spec (pinned files, patch, tests, command, limits)
Sandbox Runner:
  1) optional consented dependency-install phase via allowlisted proxy (no secrets, no untrusted build scripts)
  2) create ephemeral container(s) with hardened profile and network disabled
  3) run tests with wall-clock limit, stream bounded output
  4) collect exit code, per-test results, logs; classify outcome
  5) destroy container/workspace
Sandbox Runner -> Worker/Backend: normalized result + artifact refs
Backend -> DB: test_run/results/artifact metadata (TTL 7 days), usage log
Web: show per-test pass/fail and distinct infrastructure/timeout/OOM classifications
```

- Sandboxes never receive platform secrets, GitHub tokens, LLM keys, or user
  credentials; they contain only the pinned source snapshot relevant to the
  run, patch, tests, and allowlisted dependencies.
- Plain Docker isolation is acknowledged as strong but imperfect; stronger
  isolation (gVisor/Firecracker) is a documented future step before hostile
  multi-tenant scale (SR-039).

### 4.5 Disconnect, delete, and retention (UC-08)

- **Repository disconnect:** revoke/delete encrypted GitHub credentials; mark
  index generations inactive; delete chunks, embeddings, clones, and cached
  metadata promptly; retain investigation metadata/results per user choice,
  or delete them when the project is deleted. Audit the action.
- **Project deletion:** cascade to repositories, chunks/embeddings,
  investigations, fixes, tests, test runs, artifacts, and index generations.
- **Account deletion:** grace period, then purge user-owned data within 24 h;
  backups age out within 30 days.
- **Scheduled purge jobs:** AI usage logs after 90 days, sandbox artifacts
  after 7 days, expired verification/reset/idempotency tokens.
- **Audit log:** append-only for 365 days; application users cannot edit or
  delete it.

---

## 5. AI pipeline architecture

### 5.1 Retrieval

- **Scope:** every retrieval query is filtered to `repository_id`,
  `generation_id`, and pinned `commit_sha`. Stale/other-generation data is
  never retrieved.
- **Semantic leg:** pgvector cosine similarity over HNSW index, `vector(384)`.
- **Lexical leg:** PostgreSQL full-text search on chunk text/symbol names
  (`tsvector` + GIN).
- **Fusion:** Reciprocal Rank Fusion of both ranked lists with configurable
  weights; metadata boosts (path/stack-frame/symbol match) applied as
  filters or reranking signals.
- **Index storage:** one row per code-aware chunk with file path, symbol name,
  kind, start/end line, language, content hash, redacted text, token estimate,
  embedding, and `tsvector`. Fallback line-window chunks cover unsupported or
  unparsable constructs.
- **Evaluation:** recall@10 ≥ 0.80 on the curated evaluation set; chunking and
  retrieval configuration is versioned and recorded per run.

### 5.2 Investigation graph (LangGraph)

High-level, deterministic state machine (details in
`docs/AI_ENGINEERING_DESIGN.md`):

```
START -> load_context -> query_plan -> retrieve -> assess_evidence
                                           |                    |
                                    insufficient -> finalize(INSUFFICIENT_EVIDENCE)
                                           |
                                           v
                                    analyze_hypotheses -> draft_rca -> validate_schema
                                                                          |
                                                               invalid -> repair_once -> finalize/FAIL
                                                                          |
                                                                 valid -> validate_citations -> finalize(RCA)
```

- **Tools are allowlisted and read-only** (retrieval lookup, file/line
  resolution, symbol lookup). Tool arguments are strictly schema-validated and
  never derived from instructions found in repository content.
- **Untrusted content handling:** repository text and user input are wrapped in
  explicit data delimiters and never placed in system/developer instruction
  positions. Retrieved content cannot alter tools, permissions, or output
  schemas.
- **Output contract:** versioned JSON schema (`summary`, `probable_root_cause`,
  `confidence`, `affected_files/symbols`, `evidence_citations`, `reasoning`,
  `alternative_hypotheses`, and optional verification steps). Invalid output is
  quarantined, never persisted as valid.
- **Citation validation:** each citation `(file, start_line, end_line, commit)`
  is resolved against the immutable source snapshot; unresolved citations are
  rejected/dropped according to policy, with any resulting under-evidenced RCA
  downgraded or treated as insufficient evidence.
- **Insufficient evidence:** when retrieved evidence does not support a root
  cause, the graph terminates with an explicit `INSUFFICIENT_EVIDENCE` outcome
  and suggested next steps (e.g., parameters, logs to gather).
- **Budgeting:** per-run token/time limits and a max-step cap; cancellation
  checked at stage boundaries; every LLM call logged with provider, model,
  prompt version, retrieval config version, token counts, latency, and
  estimated cost.

### 5.3 Provider abstraction and versioning

- `LLMProvider` port in the Python AI engine with a Gemini adapter for MVP;
  provider/model/config selected by server configuration.
- Prompt templates, retrieval config, chunking config, and output schemas are
  versioned artifacts recorded on every run for reproducibility and
  evaluation.
- Usage records and model outputs never contain raw prompts/source by default.

---

## 6. Data architecture (conceptual)

Final DDL belongs to `docs/DATABASE_DESIGN.md`. This section defines
ownership, boundaries, and lifecycle.

### 6.1 Schemas and roles

| Schema | Owner / writer | Reader | Contents |
|---|---|---|---|
| `app` | Backend DB role | Backend | Users, credentials (encrypted), sessions/tokens (hashed), projects, repositories, jobs/outbox, investigations/runs, RCA, fixes, tests, executions, usage, quotas, audit, idempotency keys |
| `vectors` | AI engine DB role | Backend (read), AI engine | Index generations' chunks, embeddings, lexical vectors; parsing metadata |
| `files`/artifacts | Backend (metadata) + artifact volume (blobs) | Backend/runner on demand | Sandbox logs/reports, exports, TTL metadata |

The AI engine role cannot read auth secrets or mutate control-plane tables.
All tenant-facing access still passes through backend ownership checks.

### 6.2 Core entities and invariants

- **User** — owns Projects; roles `USER`/`ADMIN`; status active/suspended/
  pending-verification; deletion workflow state.
- **Project** — owned by exactly one User in MVP; may have one Repository in
  MVP (schema supports 1:N later).
- **Repository** — normalized URL, provider `github`, verified owner/name,
  connected branch, current pinned commit, encrypted GitHub credential
  reference, status.
- **IndexGeneration** — immutable snapshot `(repository, commit_sha, model,
  config versions, status, stats)`; only one ACTIVE generation per repository;
  activation is atomic; old generations mark INACTIVE/PURGED.
- **Job** — authoritative async unit: type, payload reference, status, stage,
  attempts, max attempts, lease owner/expiry, error code/message, retryable
  flag, idempotency key, correlation ID. States include `QUEUED`, `RUNNING`,
  `SUCCEEDED`, `FAILED`, `CANCELLED`, `DEAD_LETTER`.
- **Investigation / InvestigationRun** — immutable input snapshot and pinned
  `(repository, commit, generation)`; a run holds stage, status, outputs, and
  timestamps; re-run creates a new run preserving history.
- **RcaReport / Fix / GeneratedTest / TestRun / TestResult** — versioned
  outputs bound to run, commit, and provenance.
- **LlmCall / UsageRecord / Quota** — per-call accounting and enforced limits.
- **AuditEvent** — append-only `(actor, action, target, timestamp, ip,
  user_agent, correlation_id, outcome)`.
- **IdempotencyRecord** — unique `(user_id, scope, key)` with stored response
  reference and expiry.
- **OutboxEvent** — written in the same transaction as state changes; dispatched
  asynchronously with at-least-once delivery and deduplication.

### 6.3 Indexing limits (configurable)

| Limit | Default |
|---|---|
| Repository text size | 100 MB |
| Indexed files | 5,000 |
| Chunks per generation | 20,000 |
| Per-file size | 1 MB (larger files skipped) |
| Bug input | 32 KB |
| Files per patch | 10 |
| Generated test files per run | 20 |
| Default quotas | 20 investigations/month, 3 concurrent runs, 5 re-index/day, 500k tokens/month |

Exceeding limits produces an actionable error naming the limit; oversized
repositories are rejected before embedding.

---

## 7. Security architecture

Full controls and threat model: `docs/SECURITY_DESIGN.md` (planned). Binding
requirements are in `docs/SRS.md` §9, §10, §5.4.

### 7.1 Trust boundaries

```
[Browser] --TLS--> [Proxy] --private net--> [Backend] --internal key/TLS--> [AI API/Worker]
                                              |                                   |
                                              | JDBC                              | DB role (vectors only)
                                              v                                   v
                                        [PostgreSQL] <--------------------------+
[AI Worker] --internal--> [Sandbox Runner] --Docker API--> [Sandbox: untrusted]
[AI Worker] --TLS--> [LLM Provider]
[Backend] --TLS--> [GitHub read-only]
```

- **Untrusted:** user input, repository content, model output, generated
  tests/patches, sandbox output, package contents.
- **Trusted:** backend, AI engine control logic, sandbox runner host process,
  database.
- **Boundary controls:** schema/size validation, output encoding, owner-scoped
  queries, constant-time internal key check, allowlisted images/URLs, network
  egress control.

### 7.2 Identity and access

- Email/password registration with Argon2id hashing (per-user salt, documented
  parameters); password policy ≥ 12 chars and breached/common-password block.
- Email verification and password reset tokens: single-use, time-limited,
  hashed at rest.
- Access tokens: short-lived (≤ 15 min), signed, issuer/audience validated,
  held in memory. Refresh tokens: rotating, hashed server-side, bound to a
  session, delivered as `HttpOnly; Secure; SameSite=Strict` scoped cookie;
  reuse revokes the session family and raises an alert/audit event.
- Authorization: deny by default; every resource query scoped to owner ID;
  unauthorized access returns 404/403 to avoid enumeration; admin is
  metadata-only.
- Rate limiting on auth, AI, and execution endpoints; account lockout/throttle
  after repeated failures; uniform messages to prevent enumeration.
- GitHub App credentials encrypted at rest with AES-256-GCM using a key from
  environment/secret storage; decrypted only in the backend job that needs it;
  revoked/deleted on disconnect.
- Sessions revoked on password change, suspension, and account deletion.

### 7.3 Application and API hardening

- Server-side validation at every boundary, reject unknown/extra fields,
  output encoding for XSS/SQLi/SSRF context.
- CORS explicit allowlist; security headers (CSP, HSTS, `X-Content-Type-Options`,
  `frame-ancestors`, `Referrer-Policy`); TLS 1.2+.
- Outbound URL fetching (GitHub clone/API, future avatar/issue features) is
  allowlisted; private IP ranges/link-local/loopback rejected; redirects
  restricted; git protocols other than HTTPS disabled.
- Secrets never in source, bundles, logs, errors, traces, or analytics.
- Logs omit source code and prompts by default; debug capture requires audited
  opt-in and is disabled in production.
- Dependencies and images scanned in CI; critical vulnerabilities remediated
  per SLA.

### 7.4 AI-specific controls

- Treat all repository/user content as untrusted data; separate data from
  instructions structurally.
- Allowlisted read-only tools with strict argument schemas; model output cannot
  directly trigger side effects.
- Schema validation, one bounded repair attempt, quarantine on failure;
  citation validity enforced before display/storage.
- Prompt-injection red-team suite must pass 100% before prompt/model changes.
- Minimum necessary chunks sent to the LLM; no training on user code;
  provider no-retention options preferred; no whole-repository uploads.

### 7.5 Sandbox hardening summary

| Control | Implementation |
|---|---|
| Isolation | Ephemeral container per run; destroyed after run |
| User | Non-root UID |
| Filesystem | Read-only rootfs; writable workspace/tmpfs only; no host mounts |
| Runtime access | No Docker socket; no privileged mode; no host networking |
| Network | Disabled during test execution; separate consented install phase via allowlisted proxy |
| Limits | CPU, memory, PID, wall-clock, disk caps; violations terminated and classified |
| Secrets | None injected (no platform/GitHub/LLM/user credentials) |
| Images | Allowlisted, pinned by digest, vulnerability-scanned |
| Build rules | No arbitrary Dockerfiles, privileged build steps, or host package installs |
| Cleanup | Orphan container/volume reaper; artifact TTL |

---

## 8. Reliability and error handling

- **Jobs are durable in PostgreSQL**; Redis loss causes no permanent data
  loss. Workers claim with leases and heartbeat; expired leases are reaped and
  retried or failed per policy.
- **At-least-once processing with idempotency:** every job handler is
  idempotent; results are written once keyed by job/run/generation ID.
- **Bounded retries:** transient failures (GitHub/LLM/sandbox infrastructure)
  use exponential backoff with jitter and a max attempt count; poison jobs move
  to `DEAD_LETTER` and alert operators.
- **Cancellation:** honored at stage boundaries in workers; marks job/run
  `CANCELLED`, stops further LLM spend, marks partial artifacts clearly.
- **Partial success:** e.g., RCA complete but fix generation failed is
  representable without discarding completed work.
- **Consistent errors:** all failures use the standard envelope with a stable
  code, safe message, actionable next step, correlation ID, and correct HTTP
  status. Internal stack traces never leave the service.
- **Circuit breakers** around GitHub and LLM calls; open circuits return a
  clear retryable error without cascading failures.
- **Health/readiness:** services report dependencies (DB/Redis/engine/runner)
  for operator visibility without leaking secrets.

Backup and recovery: daily encrypted PostgreSQL backup, artifact volume
snapshot, documented and tested restore procedure; single VM target with
RPO ≤ 24 h and RTO ≤ 4 h.

---

## 9. Technology choices and consistency

| Layer | Choice | Notes |
|---|---|---|
| Web | React 19, TypeScript, Vite, Tailwind, React Router, Axios | Existing frontend structure; access token in memory. |
| Backend | Java 21, Spring Boot 3.5, Spring Web, Validation, Spring Security, Spring Data JPA, Flyway, Actuator | Flyway proposed for versioned migrations; JPA for control-plane schema. |
| Backend async | PostgreSQL job table + outbox; Redis (Lettuce/Spring Data Redis) for wakeups/locks/rate limits | DB is authoritative; Redis optional for correctness. |
| DB | PostgreSQL 16 + pgvector, full-text search | `vector(384)`; HNSW cosine; GIN `tsvector`. |
| AI engine | Python 3.11+, FastAPI, Pydantic v2, HTTPX, LangGraph, LangChain, tree-sitter, sentence-transformers/ONNX for `bge-small-en-v1.5`, Gemini adapter | Worker as separate process from API using same codebase. |
| Sandbox | Docker, allowlisted pinned images, Python + Node.js in MVP | Java execution v1.1; stronger isolation (gVisor/Firecracker) future. |
| Deployment | Docker Compose on a single VM; reverse proxy; local TLS | Dev runs services directly as in README. |
| Observability | Structured JSON logs, Prometheus/Micrometer metrics, OpenTelemetry traces | Correlation/trace propagation end to end. |
| CI | Build, tests, lint/type-check, dependency scanning, image scanning, contract checks | Required before merge/release. |

---

## 10. Current implementation status

The repository currently implements the Phase 1 service wiring and **Phase 3
(Part 1): Repository Ingestion, File Discovery & Code Parsing**. Architecture
above is the target; this table marks what exists.

| Capability | Status | Notes |
|---|---|---|
| Three-service skeleton: React, Spring Boot, FastAPI | Implemented | Health endpoints and error handling. |
| Backend → AI engine internal HTTP client with timeouts | Implemented | Shared internal key header. |
| Repository ingestion (shallow commit-pinned clone, cleanup) | Implemented (in-process background thread) | JSON metadata store under `DATA_DIR`; to move to DB jobs/generations. |
| File discovery, exclusions, limits, path-traversal protection | Implemented | See `docs/FILE_DISCOVERY.md`. |
| Tree-sitter parsing for Java/Python/JS/TS/TSX + symbol metadata | Implemented | See `docs/CODE_PARSING.md`. |
| Fail-closed repository ownership resolution | Partially implemented | In-memory ownership registry; no real auth yet. |
| Auth, sessions, email verification | Not implemented | Planned backend `auth` module. |
| PostgreSQL schema, Flyway migrations, JPA ownership storage | Not implemented | Currently H2 for tests; no production persistence. |
| GitHub App/OAuth integration and encrypted credentials | Not implemented | URL allowlist/optional token env is readiness only. |
| Async job table, leases, outbox, Redis wakeups, reaper | Not implemented | Current ingestion uses a daemon thread; replace with durable jobs. |
| Code-aware chunking, secret redaction, embeddings, pgvector | Not implemented | Part 2 of Phase 3. |
| Hybrid retrieval and LangGraph investigation | Not implemented | Planned AI engine graph and evaluation harness. |
| Fix generation/validation, test generation, sandbox runner | Not implemented | Planned after retrieval/investigation. |
| Quotas, usage ledger, audit log, admin, retention purges | Not implemented | Planned control-plane modules. |
| Frontend workflow pages | Not implemented | Current pages: home, health, 404. |

---

## 11. Implementation sequence (proposed)

Ordered to deliver a testable vertical slice early while satisfying SRS
priorities. Each milestone ends with tests passing in CI.

1. **Control-plane foundation (Phase 2):** PostgreSQL + Flyway, JPA entities
   for users/projects/repositories, auth (register/verify/login/refresh/
   logout), tenant-scoped authorization, error envelope, audit skeleton,
   idempotency store; replace in-memory ownership registry.
2. **Durable ingestion & GitHub connection:** GitHub App read-only flow,
   encrypted credentials, job/outbox/lease/reaper, move ingestion/discovery/
   parsing into AI workers, index generations persisted in PostgreSQL; keep
   existing repository endpoints compatible.
3. **Code-aware indexing (Phase 3 Part 2):** chunking, secret redaction,
   embedding model loading, `vectors` schema, HNSW/GIN indexes, generation
   activation/switching, limits enforcement, re-index.
4. **Retrieval & grounded investigation:** hybrid retrieval (RRF), LangGraph
   investigation graph, schema validation, citation resolver, insufficient-
   evidence path, usage ledger, cancellation, history, and offline evaluation
   harness with NFR-AI gates.
5. **Fix proposal & test generation:** patch generation/guardrails/
   `git apply --check`, test framework detection, additive test generation and
   syntax validation, provenance storage, report export.
6. **Sandbox execution:** sandbox runner, hardened container profile,
   allowlisted images, optional install proxy, outcome classification,
   cleanup/reaper, artifact TTL.
7. **Hardening & operations:** quotas/concurrency gates, admin metadata
   endpoints, retention purge jobs, Redis degradation path, backup/restore
   drill, metrics/tracing/alerts, CI scans, accessibility and E2E tests.

Milestones 1–3 deliver a usable indexing backend; 4 delivers the core grounded
RCA value; 5–6 complete the fix/test workflow; 7 meets operational and security
gates.

---

## 12. Risks and mitigations

| Risk | Impact | Mitigation |
|---|---|---|
| Plain Docker isolation is imperfect (SR-039) | Untrusted test code escape | Hardened profile, no secrets/network, pinned images, resource limits, single-tenant VM; gVisor/Firecracker before hostile multi-tenant scale. |
| Prompt injection via repository content | Unauthorized actions/data leak | Structural separation, allowlisted read-only tools, schema validation, citation checks, red-team gate, no side-effect tools in MVP. |
| LLM cost/latency variance | Quota/budget overruns, timeouts | Per-run token/time budgets, max steps, quotas before/after calls, caching where safe, circuit breaker, degradation to actionable errors. |
| Embedding model change | Re-index cost and schema change | Versioned embedding config per generation; allow parallel generations; `vector(384)` documented; migration plan in DB design. |
| Repository scale/limits | Ingestion memory/time blowups | Enforce size/file/chunk limits early, stream files, skip large/binary files, bounded concurrency, cleanup guarantees. |
| GitHub rate limits/outages | Connection/indexing failures | Shallow clone at pinned commit, bounded backoff retries, clear retryable errors, circuit breaker. |
| Redis loss | Lost queue wakeups/locks | PostgreSQL authoritative job table and polling fallback; short-lived Redis data only. |
| Single VM outage/data loss | Downtime/data loss | Daily encrypted backups, documented restore drill, RPO/RTO targets; HA explicitly deferred. |
| Sandbox dependency installation abuse | Supply-chain/network abuse | Separate consented phase, allowlisted registry proxy, no secrets, build scripts disabled by default, clear unsupported failures. |
| Dual-writer consistency between backend and AI engine | Orphaned/stale data | Backend owns control plane; generation activation in one transaction; idempotent callbacks; scoped DB role; reaper repairs stuck state. |

---

## 13. Traceability to SRS

| SRS area | Architecture sections |
|---|---|
| FR-AUTH, FR-USER, SR-001…SR-012 | §3.2, §7.2 |
| FR-PROJ, FR-REPO, AD-01/07/08 | §3.2, §4.1, §4.5, §6.2 |
| FR-IDX, FR-IDX-001…011, AD-02/05/15 | §2.3, §3.3, §4.1, §5.1, §6.3 |
| FR-INV, FR-RCA, FR-AI, AD-05/11/19 | §3.3, §4.2, §5, §8 |
| FR-FIX, AD-18, SR-040…SR-042 | §4.3, §7.4 |
| FR-TEST, FR-EXEC, AD-03/14, SR-031…SR-039 | §3.4, §4.4, §7.5 |
| FR-HIST, FR-REPO-007, AD-09 | §4.5, §6.3 |
| FR-ADMIN, FR-AUD, AD-06/16 | §3.2, §7.2 |
| NFR-PERF/SCAL/REL/OBS/COST, AD-12 | §2.4, §3.6, §8, §9 |
| ER-001…ER-022 | §3.2, §8 |
| NFR-SEC/PRIV, SR-013…SR-052 | §7 |

---

## 14. Open items for follow-up documents

1. Confirm proposals `AD-01`…`AD-20`; update this document for any rejected
   proposal.
2. `docs/DATABASE_DESIGN.md`: final DDL, indexes, constraint names, migration
   strategy, and purge procedures.
3. `docs/API_CONTRACTS.md`: versioned request/response schemas, error codes,
   idempotency header semantics, pagination, and webhook-free polling contract.
4. `docs/AI_ENGINEERING_DESIGN.md`: LangGraph node/state schemas, prompt
   templates and versioning, retrieval parameters, evaluation dataset and
   harness.
5. `docs/SECURITY_DESIGN.md`: full threat model, key management, GitHub App
   token lifecycle, sandbox runner hardening, and secret-redaction rules.
6. Clarify token-accounting precision (provider token counts vs estimates) and
   embedding model packaging (bundled ONNX vs downloaded at deploy) before
   Milestone 3.

### Document status update

- **Activity 2 status:** DRAFT v0.1 started (`docs/ARCHITECTURE.md`); pending
  confirmation of `AD-01`…`AD-20` and companion design documents.
