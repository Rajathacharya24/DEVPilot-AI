# Software Requirements Specification (SRS)

## DevPilot AI — Autonomous Software Engineering Assistant

| Field | Value |
|---|---|
| Document ID | DP-SRS-001 |
| Version | 0.1 (Draft for review) |
| Status | **Draft — requires stakeholder approval before Activity 2** |
| Phase | Phase 0 — Project Planning |
| Author | Engineering (prepared with AI assistance) |
| Last updated | 2026-12-12 |
| Related documents | `docs/ARCHITECTURE.md`, `docs/DATABASE_DESIGN.md`, `docs/API_CONTRACTS.md`, `docs/AI_ENGINEERING_DESIGN.md`, `docs/SECURITY_DESIGN.md` (to be produced in later activities) |

### Revision history

| Version | Date | Author | Change |
|---|---|---|---|
| 0.1 | 2026-12-12 | Engineering | Initial SRS for Activity 1 review |

### Approval

| Role | Name | Signature | Date |
|---|---|---|---|
| Product Owner | _pending_ | | |
| Technical Lead | _pending_ | | |

> **How to read this document**
> - The key words **MUST**, **MUST NOT**, **SHOULD**, **SHOULD NOT**, **MAY** are used per RFC 2119.
> - Every requirement has a unique ID. Priority: `Must` / `Should` / `Could`. Release: `MVP` / `v1.1` / `v1.2` / `v2.0`.
> - Decisions that are **not yet confirmed** are tagged `AD-xx` and collected in §15. They are proposals, not facts.
> - Anything marked *Future* is explicitly **out of MVP scope**.

---

## 1. Introduction

### 1.1 Purpose

This SRS defines the requirements for **DevPilot AI**, an AI-assisted software engineering product that helps a developer understand a codebase, investigate a bug, identify its probable root cause with code evidence, propose a fix, generate tests, and execute those tests in an isolated environment. It is the contract between product, engineering, and security for the MVP and the agreed future direction.

This document covers **requirements only**. It does not define final architecture, database DDL, API schemas, or AI prompts; those are deliverables of Activities 2–4 and companion design documents.

### 1.2 Scope

**In scope (product):**

1. User registration, authentication, and account management.
2. Connecting a GitHub repository (public or private) in read-only mode.
3. Repository ingestion, code-aware chunking, embedding generation, and semantic/hybrid retrieval.
4. Submitting a bug signal (error message, stack trace, or natural-language description).
5. An asynchronous AI investigation that produces a **root-cause analysis grounded in cited code**.
6. Generation of a **proposed unified-diff fix** (never applied automatically).
7. Generation of **unit tests** for the proposed fix.
8. **Sandboxed test execution** with strict resource and network limits.
9. Investigation history, usage/quota tracking, audit logging, and administrative controls.
10. A production-quality, single-developer-achievable MVP using the mandated stack.

**Out of scope (MVP):**

- Automatically committing, pushing, or opening pull requests.
- Applying fixes to the user's repository without explicit human action.
- GitLab, Bitbucket, Azure DevOps, or GitHub Enterprise Server.
- IDE plug-ins, CI/CD integrations, chatops, or mobile applications.
- Ticket-system integrations (Jira, Linear) and issue import.
- Multi-repo or monorepo-wide cross-project reasoning beyond one repository per project.
- Screenshot/image/audio bug input.
- Fine-tuned or self-hosted LLMs.
- Billing/subscriptions (quotas are administratively managed in MVP).
- Team collaboration, project sharing, and organization accounts.
- Non-English UI and generated content.

### 1.3 Definitions, acronyms, and glossary

| Term | Definition |
|---|---|
| **Project** | A user-owned workspace that contains exactly one connected repository (MVP) and its investigations. |
| **Repository (Repo)** | A GitHub repository at a specific branch, pinned to a commit SHA for reproducibility. |
| **Indexing / Ingestion** | The pipeline that clones, parses, chunks, embeds, and persists repository code for retrieval. |
| **Index generation** | An immutable snapshot of the index for a repository at a pinned commit. Re-indexing creates a new generation. |
| **Chunk** | A code-aware unit (function/class/method or fallback line window) stored with metadata and an embedding. |
| **Embedding** | A dense vector representation of a chunk used for semantic similarity search. |
| **RAG** | Retrieval-Augmented Generation: retrieving relevant code and supplying it to an LLM as grounded context. |
| **Hybrid retrieval** | Combining vector similarity with lexical/keyword search (and metadata filters) to improve recall. |
| **RCA** | Root Cause Analysis: the AI-produced explanation of the defect with cited evidence. |
| **Citation** | A reference to a file path, line range, and commit SHA that supports a claim. A citation is *valid* only if it resolves in the pinned commit. |
| **Groundedness / faithfulness** | Degree to which AI claims are supported by retrieved evidence rather than model priors. |
| **Fix / Patch** | A unified diff proposed by the AI. It is a proposal only and MUST NOT be applied without developer action. |
| **Sandbox** | An isolated, ephemeral Docker container used to install dependencies and execute tests with resource/network limits. |
| **Pinned commit** | The exact commit SHA an index, investigation, fix, and test run are bound to. |
| **Tenant** | A user's isolated data boundary. Every resource belongs to exactly one user in MVP. |
| **Idempotency key** | A client-supplied unique value that prevents duplicate creation of a resource or job. |
| **Prompt injection** | Malicious or accidental instructions embedded in untrusted content (code, comments, issues) that attempt to alter AI behavior. |
| **Token** | An LLM input/output unit used for cost and quota accounting. |
| **p95 / p99** | 95th / 99th percentile latency. |
| **RPO / RTO** | Recovery Point Objective / Recovery Time Objective. |
| **MVP** | Minimum Viable Product: the smallest release that delivers the end-to-end investigation → fix → test workflow safely. |

### 1.4 References

- IEEE 830-style SRS practices (structure only).
- OWASP ASVS 4.x; OWASP Top 10 for LLM Applications (prompt injection, insecure output handling, model DoS, supply chain).
- GitHub REST API and GitHub App documentation.
- Gemini API documentation; provider-agnostic LLM abstraction is a project requirement.
- pgvector documentation (HNSW/IVFFlat).
- WCAG 2.1 AA.
- Project stack mandate (React + TypeScript, Java 21 + Spring Boot, Python + FastAPI, LangGraph, LangChain, PostgreSQL + pgvector, Redis, Docker).

### 1.5 Conventions and requirement identification

| Prefix | Meaning |
|---|---|
| `FR-<AREA>-NNN` | Functional requirement |
| `NFR-<AREA>-NNN` | Non-functional requirement |
| `SR-NNN` | Security requirement |
| `ER-NNN` | Error-handling requirement |
| `UC-NN` | Use case |
| `J-N` | User journey |
| `AC-NN` | Acceptance criterion |
| `AD-NN` | Assumption / decision requiring confirmation |
| `C-NN` | System constraint |

---

## 2. Project overview

### 2.1 Problem statement

Debugging an unfamiliar codebase is slow and expensive. Developers must manually locate relevant files, reconstruct execution paths, form hypotheses, write a fix, and then author tests — often under time pressure. Existing chat assistants lack reliable grounding in the specific repository, cannot cite exact code, cannot validate that a proposed patch applies, and cannot execute tests. The result is plausible-sounding but unverified suggestions that increase review burden and risk.

DevPilot AI addresses this by combining repository-aware retrieval, multi-step AI investigation with **code evidence citations**, patch generation against a pinned commit, and **sandboxed test execution**, while keeping the developer in full control of every change.

### 2.2 Objectives and goals

| ID | Objective | Measure of success |
|---|---|---|
| OBJ-1 | Reduce time to a defensible root-cause hypothesis | Median time from submission to RCA ≤ 5 minutes for indexed repos |
| OBJ-2 | Ground every AI claim in repository evidence | 100% of citations resolve to real file/line/commit; groundedness ≥ 0.90 on the evaluation set |
| OBJ-3 | Produce actionable, reviewable fixes | ≥ 95% of generated patches apply cleanly to the pinned commit; developer-rated usefulness ≥ 60% on the curated evaluation set |
| OBJ-4 | Validate fixes with tests, safely | Generated tests run only in an isolated sandbox; ≥ 50% first-run pass rate on the evaluation set |
| OBJ-5 | Protect source code and credentials | Zero cross-tenant data access; zero secrets in logs; zero automatic code changes |
| OBJ-6 | Keep the MVP achievable by one developer | MVP delivered with a modular monolith plus one AI service; no unnecessary microservices |
| OBJ-7 | Control AI cost and latency | ≤ US$0.25 AI cost per investigation at MVP scale; hard per-user quotas |

### 2.3 Target users and personas

| Persona | Description | Primary needs | Pain today |
|---|---|---|---|
| **P1 — Application Developer (primary)** | Mid-level engineer working in an existing codebase; uses GitHub daily | Fast, trustworthy root-cause analysis; a starting patch; tests to validate it | Manual code spelunking; unreliable AI suggestions; no execution loop |
| **P2 — Tech Lead / Reviewer** | Reviews fixes and wants evidence before approval | Cited evidence, risk notes, reproducibility, audit trail | Reviewers cannot verify AI claims quickly |
| **P3 — Open-source Maintainer** | Triages issues in a repository they own | Triage assistance for stack traces; test generation | Limited time; unfamiliar contributor code |
| **P4 — Platform Admin / Operator** | Runs the deployment | User/quotas management, health visibility, cost control, audit | No operational control over AI usage or abuse |

MVP is optimized for **P1**; P2 is served by the evidence/report output; P3 is a secondary user of the same workflow; P4 is an internal/admin role.

### 2.4 Assumptions

| ID | Assumption | If false |
|---|---|---|
| AS-1 | Users have a GitHub account and can authorize read access to the target repo. | Repository connection flow must be redesigned. |
| AS-2 | Repositories are of moderate size (see limits in §9 and §12). | Need incremental/distributed indexing earlier; performance targets change. |
| AS-3 | A single LLM provider (Gemini) is acceptable for MVP, behind an abstraction. | Additional provider adapters and cost models required. |
| AS-4 | English-language code, comments, and bug reports dominate. | Retrieval and prompts need multilingual handling. |
| AS-5 | The product can send retrieved code snippets to a third-party LLM provider under its data terms, disclosed to users. | Requires self-hosted models or an on-prem deployment, expanding scope substantially. |
| AS-6 | MVP runs as a single-region deployment managed by one developer. | HA, multi-region, and DR requirements grow. |
| AS-7 | Free/low-cost tiers are acceptable during development; paid tiers for production LLM/sandbox capacity. | Cost targets and quotas must be revised. |
| AS-8 | Users understand that AI output is advisory and requires review. | Stronger in-product gating and disclaimers required. |

### 2.5 Constraints (summary; detail in §10)

| ID | Constraint |
|---|---|
| C-01 | Mandated stack: React + TypeScript; Java 21 + Spring Boot; Python + FastAPI; LangGraph; LangChain; PostgreSQL + pgvector; Redis; Docker; GitHub. |
| C-02 | MVP must be achievable by one developer; prefer a modular monolith over microservices. |
| C-03 | GitHub is the only supported SCM provider in MVP. |
| C-04 | GitHub access is **read-only** in MVP; no commits, pushes, or PRs. |
| C-05 | AI output must never be applied automatically. |
| C-06 | Bug input is text-only (error message, stack trace, description) in MVP. |
| C-07 | Single region, single deployment; English UI. |
| C-08 | Plain Docker provides strong but not perfect isolation; residual risk is acknowledged and mitigated. |
| C-09 | Prefer free/open-source tooling; keep infra cost low. |
| C-10 | Gemini API rate limits and model behavior are external dependencies. |

### 2.6 Dependencies

- GitHub API availability/permissions and rate limits.
- Gemini API availability, quotas, and acceptable-use/data-retention terms.
- Package registries (PyPI, npm) for sandbox dependency installation.
- Open-source embedding model availability (downloaded at build/deploy time).
- Container runtime/Docker on the host for sandbox execution.

---

## 3. Stakeholders, roles, and permissions

### 3.1 Actors

| Actor | Type | Description |
|---|---|---|
| **Visitor** | Human, unauthenticated | Access to registration/login and public marketing pages only. |
| **Developer** | Human, authenticated (`USER`) | Owns projects/repositories/investigations; runs the full workflow. |
| **Admin** | Human, authenticated (`ADMIN`) | Operates the platform: users, quotas, health, audit. **Cannot read private source or investigation content by default** (metadata only). |
| **GitHub** | External system | Provides OAuth/App authorization, repository content, and rate limits. |
| **LLM Provider** | External system | Gemini API (MVP), accessed only through the AI engine. |
| **AI Pipeline** | Internal system | Orchestrates retrieval, investigation, fix, and test generation. |
| **Sandbox Runner** | Internal system | Executes untrusted code/tests in isolated containers. |
| **Scheduler/Worker** | Internal system | Processes long-running asynchronous jobs. |

### 3.2 Roles

- **VISITOR** — no persisted role; unauthenticated.
- **USER (Developer)** — default role on registration.
- **ADMIN** — elevated internal role; assigned out-of-band (seed script/manual DB in MVP).
- **PROJECT_OWNER** — MVP relationship: the creating user. There is **no sharing** in MVP (`AD-07`). Future project membership roles (OWNER/EDITOR/VIEWER) are deferred to v1.2.

### 3.3 Permission matrix

Legend: ✅ allowed · ❌ denied · ◐ constrained (see notes)

| Capability | Visitor | USER (own resources) | USER (others' resources) | ADMIN |
|---|---|---|---|---|
| Register / log in | ✅ | ✅ | ✅ | ✅ |
| Manage own profile / password / sessions | ❌ | ✅ | ❌ | ✅ (own) |
| Create project | ❌ | ✅ | — | ❌ (no user projects by policy) |
| Connect / disconnect repository | ❌ | ✅ | ❌ | ❌ |
| View project metadata | ❌ | ✅ | ❌ | ◐ (metadata only, for operations) |
| View source code / chunks / embeddings | ❌ | ✅ | ❌ | ❌ (including break-glass: ❌ in MVP) |
| Create / cancel investigation | ❌ | ✅ | ❌ | ❌ |
| View investigation content (RCA, fix, tests, logs) | ❌ | ✅ | ❌ | ❌ (MVP) |
| Execute tests in sandbox | ❌ | ✅ | ❌ | ❌ |
| Apply changes to GitHub | ❌ | ❌ (not available in MVP) | ❌ | ❌ |
| View own usage / quota | ❌ | ✅ | — | ✅ (own) |
| List users / suspend users | ❌ | ❌ | ❌ | ✅ |
| Adjust quotas / limits | ❌ | ❌ | ❌ | ✅ |
| View global audit log | ❌ | ❌ | ❌ | ✅ |
| View own security activity | ❌ | ✅ (SHOULD) | — | ✅ |
| Delete own account and data | ❌ | ✅ | ❌ | ◐ (only via user request tooling) |

**Authorization rule (normative):** Every data access MUST be scoped by the authenticated user's ownership in the database query itself (not by post-fetch filtering). Admin access to user source code is denied by default; any future break-glass access requires an explicit, audited feature (`AD-06`).

---

## 4. Functional requirements

> Priorities: `Must` (MVP required), `Should` (MVP if feasible, may slip to v1.1), `Could` (nice-to-have). Release labels define the target release.

### 4.1 Authentication and session management

| ID | Requirement | Priority | Release |
|---|---|---|---|
| FR-AUTH-001 | The system MUST allow registration with a unique email and a password; passwords are stored only as a memory-hard hash (Argon2id) | Must | MVP |
| FR-AUTH-002 | The system MUST verify email ownership via a time-limited, single-use token before the account can connect repositories | Must | MVP |
| FR-AUTH-003 | The system MUST authenticate with email + password and MUST rate-limit and temporarily lock accounts after repeated failures | Must | MVP |
| FR-AUTH-004 | The system MUST issue a short-lived access token and a rotating refresh token; refresh-token reuse MUST revoke the session family | Must | MVP |
| FR-AUTH-005 | The system MUST support logout (single session) and revoke-all-sessions | Must | MVP |
| FR-AUTH-006 | The system MUST support password reset via a time-limited, single-use email token | Must | MVP |
| FR-AUTH-007 | The system MUST allow a user to change their password after re-authentication | Must | MVP |
| FR-AUTH-008 | The system MUST support connecting a GitHub identity/authorization for repository access; "Sign in with GitHub" is optional | Must (connect) / Could (login) | MVP / v1.1 |
| FR-AUTH-009 | The system SHOULD list active sessions/devices and allow individual revocation | Should | v1.1 |
| FR-AUTH-010 | The system SHOULD emit security notifications (new login, password change, repo connection) | Should | v1.1 |
| FR-AUTH-011 | The system MUST support account deletion with a documented grace period and purge the user's source-derived data | Must | MVP |
| FR-AUTH-012 | The system MAY support TOTP MFA and enterprise SSO/OIDC | Could | v1.2 / v2.0 |
| FR-AUTH-013 | The system MUST record authentication and authorization security events in the audit log | Must | MVP |

### 4.2 User profile and usage

| ID | Requirement | Priority | Release |
|---|---|---|---|
| FR-USER-001 | A user MUST be able to view and update display name, avatar URL, timezone, and preferences | Must | MVP |
| FR-USER-002 | A user MUST be able to view current usage (investigations, tokens, estimated cost) against quota | Must | MVP |
| FR-USER-003 | A user SHOULD be able to configure notification preferences | Should | v1.1 |
| FR-USER-004 | A user MUST be able to view their own recent security activity | Should | v1.1 |

### 4.3 Projects

| ID | Requirement | Priority | Release |
|---|---|---|---|
| FR-PROJ-001 | A user MUST be able to create a project with a name and optional description; projects are private to the owner | Must | MVP |
| FR-PROJ-002 | A user MUST be able to list, search, sort, and paginate their projects | Must | MVP |
| FR-PROJ-003 | A user MUST be able to view project details, connected repo, index status, and investigation counts | Must | MVP |
| FR-PROJ-004 | A user MUST be able to rename/update a project and archive it | Must | MVP |
| FR-PROJ-005 | A user MUST be able to delete a project; deletion MUST cascade to its repo data, chunks, embeddings, investigations, fixes, tests, and artifacts | Must | MVP |
| FR-PROJ-006 | A project MUST support exactly one connected repository in MVP; the data model MUST allow multiple repositories in a future release | Must | MVP |
| FR-PROJ-007 | A user SHOULD be able to configure project-level defaults (default branch, excluded paths, retrieval settings within allowed ranges) | Should | v1.1 |
| FR-PROJ-008 | A project MAY support multiple members with OWNER/EDITOR/VIEWER roles | Could | v1.2 |

### 4.4 GitHub repository connection

| ID | Requirement | Priority | Release |
|---|---|---|---|
| FR-REPO-001 | The system MUST let a user authorize GitHub access via a GitHub App installation (recommended) or OAuth App, requesting **read-only** repository permissions | Must | MVP |
| FR-REPO-002 | The system MUST list repositories the user can access, with pagination and search | Must | MVP |
| FR-REPO-003 | The system MUST validate repository access at connection time and at every sync, and MUST record the verified owner/name and default branch | Must | MVP |
| FR-REPO-004 | The system MUST allow selecting a branch and MUST pin all downstream artifacts to the resolved commit SHA | Must | MVP |
| FR-REPO-005 | The system MUST support private repositories for authorized users | Must | MVP |
| FR-REPO-006 | The system MUST let a user trigger a manual re-sync/re-index and show sync status | Must | MVP |
| FR-REPO-007 | The system MUST let a user disconnect a repository, revoke stored tokens, and purge code-derived data (chunks, embeddings, cached clones) promptly | Must | MVP |
| FR-REPO-008 | The system MUST store GitHub credentials encrypted at rest and MUST never expose them to the frontend | Must | MVP |
| FR-REPO-009 | The system SHOULD automatically detect new commits via webhook and mark the index stale; auto-reindex requires confirmation or policy | Should | v1.1 |
| FR-REPO-010 | The system MAY support GitHub Enterprise Server and other SCM providers | Could | v2.0 |

### 4.5 Repository analysis and indexing

| ID | Requirement | Priority | Release |
|---|---|---|---|
| FR-IDX-001 | The system MUST start an asynchronous indexing job after a repository is connected or when a new index is requested | Must | MVP |
| FR-IDX-002 | The system MUST use a shallow, commit-pinned clone (or equivalent content API) into ephemeral storage and MUST clean it up afterward | Must | MVP |
| FR-IDX-003 | The system MUST detect primary languages, build systems, dependency manifests, and test frameworks, and persist the result | Must | MVP |
| FR-IDX-004 | The system MUST chunk code in a code-aware manner (function/class/method boundaries) with fallback windows, preserving file path, symbol names, line ranges, and commit SHA | Must | MVP |
| FR-IDX-005 | The system MUST generate embeddings for chunks with a single configured embedding model per index generation and persist them for similarity search | Must | MVP |
| FR-IDX-006 | The system MUST expose index status (QUEUED, RUNNING, COMPLETED, FAILED, CANCELLED), progress, stage, and actionable error details | Must | MVP |
| FR-IDX-007 | The system MUST support re-indexing as a new immutable index generation; the previous usable generation remains active until the new one succeeds | Must | MVP |
| FR-IDX-008 | The system MUST enforce repository limits (files, text size, chunk count, per-file size) and reject oversized repositories with an actionable error before embedding | Must | MVP |
| FR-IDX-009 | The system MUST respect `.gitignore` and built-in exclusions (VCS, vendored dependencies, build outputs, binaries, lockfiles, minified assets) | Must | MVP |
| FR-IDX-010 | The system MUST redact detected secrets from chunk text and logs before persistence and before sending context to an LLM | Must | MVP |
| FR-IDX-011 | The system MUST support primary analysis for Python, Java, and TypeScript/JavaScript in MVP | Must | MVP |
| FR-IDX-012 | The system SHOULD perform incremental re-indexing based on changed files/commits | Should | v1.1 |
| FR-IDX-013 | The system MAY support additional languages (Go, C#, Ruby, Kotlin, Rust) | Could | v1.1+ |

### 4.6 Bug investigations

| ID | Requirement | Priority | Release |
|---|---|---|---|
| FR-INV-001 | A user MUST be able to create an investigation under a READY project by submitting an error message, stack trace, and/or natural-language bug description | Must | MVP |
| FR-INV-002 | An investigation MUST be bound to a repository, branch, pinned commit, and index generation | Must | MVP |
| FR-INV-003 | The system MUST validate input size/format, reject empty or oversized input, and redact detected secrets before storage/LLM use | Must | MVP |
| FR-INV-004 | Investigations MUST run asynchronously with a persisted lifecycle: QUEUED → RETRIEVING → ANALYZING → GENERATING_FIX → GENERATING_TESTS → COMPLETED / FAILED / CANCELLED (stages may be skipped when not requested) | Must | MVP |
| FR-INV-005 | The user MUST be able to cancel an in-flight investigation; cancellation MUST stop further AI spend and mark the job CANCELLED | Must | MVP |
| FR-INV-006 | The system MUST expose progress/stage updates so the UI can poll or stream progress | Must | MVP |
| FR-INV-007 | Create-investigation and other job-creating endpoints MUST support idempotency keys to prevent duplicate jobs | Must | MVP |
| FR-INV-008 | A user MUST be able to re-run an investigation, creating a new run while preserving prior history | Must | MVP |
| FR-INV-009 | A user SHOULD be able to attach a log file (text) as additional evidence | Should | v1.1 |
| FR-INV-010 | The system MAY create investigations directly from a GitHub issue URL | Could | v1.2 |
| FR-INV-011 | The system MAY support screenshot input via OCR/vision models | Could | v2.0 |

### 4.7 Root-cause analysis

| ID | Requirement | Priority | Release |
|---|---|---|---|
| FR-RCA-001 | The AI MUST retrieve relevant code using hybrid retrieval (semantic + lexical + metadata filters) scoped to the investigation's index generation | Must | MVP |
| FR-RCA-002 | The AI MUST produce a structured RCA containing: summary, probable root cause, confidence, affected files/symbols, evidence citations (file, line range, commit), reasoning steps, and alternative hypotheses | Must | MVP |
| FR-RCA-003 | Every evidence citation MUST resolve to real content in the pinned commit; the system MUST validate citations and reject or downgrade invalid ones | Must | MVP |
| FR-RCA-004 | The AI MUST explicitly report insufficient evidence instead of fabricating a root cause when retrieved evidence is inadequate | Must | MVP |
| FR-RCA-005 | RCA output MUST conform to a versioned JSON schema and be rejected/quarantined if validation fails | Must | MVP |
| FR-RCA-006 | The RCA SHOULD distinguish confirmed findings from hypotheses and list reproduction/verification steps | Should | MVP |

### 4.8 Code fix generation

| ID | Requirement | Priority | Release |
|---|---|---|---|
| FR-FIX-001 | The AI MUST generate a unified-diff patch against the pinned commit, limited to the files it can justify with evidence | Must | MVP |
| FR-FIX-002 | The fix MUST include a human-readable explanation, rationale, risk/compatibility notes, and rollback guidance | Must | MVP |
| FR-FIX-003 | The system MUST NOT apply, commit, push, or open a pull request for any generated fix in MVP; the fix is a proposal the developer copies/downloads | Must | MVP |
| FR-FIX-004 | The system MUST verify the patch applies cleanly to the pinned commit (`git apply --check` or equivalent) before presenting it as valid | Must | MVP |
| FR-FIX-005 | The system MUST block or flag patches that introduce secrets, suspicious network calls, or new dependencies without explicit disclosure | Must | MVP |
| FR-FIX-006 | The system MUST provide the patch as downloadable `.patch`/`.diff` and viewable diff with file/line context | Must | MVP |
| FR-FIX-007 | The system SHOULD produce multiple ranked candidate fixes with trade-offs | Should | v1.2 |
| FR-FIX-008 | The system MAY create a pull request from a user-approved patch in a future release, requiring explicit consent and write scopes | Could | v1.1 |

### 4.9 Test generation

| ID | Requirement | Priority | Release |
|---|---|---|---|
| FR-TEST-001 | The AI MUST generate unit tests that target the reported defect and/or the proposed fix | Must | MVP |
| FR-TEST-002 | The system MUST detect the repository's test framework/conventions and generate tests in the correct location/format where supported | Must | MVP |
| FR-TEST-003 | Generated tests MUST come with an explicit, reproducible test command and any required fixture/setup notes | Must | MVP |
| FR-TEST-004 | Generated tests MUST NOT modify, weaken, or delete existing tests; only additive test files/changes are allowed | Must | MVP |
| FR-TEST-005 | Generated tests MUST avoid network, destructive filesystem, and credential-dependent behavior by default | Must | MVP |
| FR-TEST-006 | The system MUST validate that generated test files are syntactically parsable for the target language before execution | Must | MVP |
| FR-TEST-007 | The system SHOULD report coverage delta for the changed lines | Should | v1.2 |
| FR-TEST-008 | The system MAY generate integration/E2E tests in a separate, opt-in mode | Could | v2.0 |

### 4.10 Sandboxed test execution

| ID | Requirement | Priority | Release |
|---|---|---|---|
| FR-EXEC-001 | The system MUST execute tests in an ephemeral, isolated container created per run and destroyed afterward | Must | MVP |
| FR-EXEC-002 | The sandbox MUST run as a non-root user with a read-only root filesystem, writable temp/workspace only, no host mounts, and no access to the container runtime socket | Must | MVP |
| FR-EXEC-003 | The sandbox MUST enforce CPU, memory, PID, and wall-clock limits and MUST classify timeouts/OOM distinctly from test failures | Must | MVP |
| FR-EXEC-004 | The sandbox MUST have network access disabled by default during test execution | Must | MVP |
| FR-EXEC-005 | Dependency installation, if needed, MUST occur in a separate controlled phase using an allowlisted package-registry proxy, with no platform secrets present and after explicit user consent for untrusted build scripts | Must | MVP |
| FR-EXEC-006 | The system MUST use allowlisted runner images pinned by digest, matched to supported ecosystems | Must | MVP |
| FR-EXEC-007 | The system MUST capture exit code, stdout/stderr (bounded), per-test results where parseable, and artifacts (logs/reports) with a limited retention period | Must | MVP |
| FR-EXEC-008 | The system MUST enforce per-user and global concurrency limits and MUST clean up orphaned containers | Must | MVP |
| FR-EXEC-009 | The system MUST NOT inject platform secrets, tokens, or user credentials into the sandbox | Must | MVP |
| FR-EXEC-010 | The system SHOULD support Python (pytest/unittest) and Node.js (Jest/Vitest) test execution in MVP | Should | MVP |
| FR-EXEC-011 | The system SHOULD support Java (Maven/Gradle) test execution | Should | v1.1 |
| FR-EXEC-012 | The system MAY use stronger isolation (gVisor/Firecracker/microVM) and full build-system support | Could | v2.0 |

### 4.11 Investigation history and artifacts

| ID | Requirement | Priority | Release |
|---|---|---|---|
| FR-HIST-001 | A user MUST be able to list their investigations with filters (project, status, date) and pagination | Must | MVP |
| FR-HIST-002 | A user MUST be able to open an investigation and view its inputs, RCA, fix, tests, execution results, and timestamps | Must | MVP |
| FR-HIST-003 | A user MUST be able to delete an investigation and its artifacts | Must | MVP |
| FR-HIST-004 | A user SHOULD be able to export an investigation report as Markdown/JSON | Should | MVP |
| FR-HIST-005 | A user MAY compare two investigations or share a read-only link with expiry | Could | v1.2 |

### 4.12 AI usage, quota, and evaluation

| ID | Requirement | Priority | Release |
|---|---|---|---|
| FR-AI-001 | The system MUST log every LLM call with provider, model, prompt version, token counts, latency, estimated cost, and investigation/run correlation | Must | MVP |
| FR-AI-002 | The system MUST enforce per-user monthly token/cost quotas and per-user concurrency limits before and after AI work | Must | MVP |
| FR-AI-003 | The system MUST version prompt templates and retrieval/chunking configuration, and record the version used per AI call | Must | MVP |
| FR-AI-004 | The system MUST validate all model outputs against schemas and apply guardrails before persistence or display | Must | MVP |
| FR-AI-005 | The system MUST support an offline evaluation harness that measures retrieval and answer quality against a curated dataset | Must | MVP |
| FR-AI-006 | The system SHOULD expose a user-facing usage dashboard and admin cost overview | Should | MVP |
| FR-AI-007 | The system SHOULD support model/provider configuration via server configuration without code changes; an admin UI may follow | Should | v1.1 |
| FR-AI-008 | The system SHOULD collect explicit developer feedback (helpful / not helpful, accepted / rejected) on RCA and fixes | Should | MVP |

### 4.13 Administration and audit

| ID | Requirement | Priority | Release |
|---|---|---|---|
| FR-ADMIN-001 | An admin MUST be able to list/search users and view status and usage metadata (never source code or investigation content in MVP) | Must | MVP |
| FR-ADMIN-002 | An admin MUST be able to suspend/reactivate users and adjust quotas/limits | Must | MVP |
| FR-ADMIN-003 | An admin MUST be able to view system health: API status, queue depth, worker health, sandbox failures, LLM error rates | Must | MVP |
| FR-ADMIN-004 | An admin SHOULD be able to toggle feature flags and supported ecosystems | Should | v1.1 |
| FR-ADMIN-005 | An admin MAY perform break-glass access to investigation content with a mandatory reason, time limit, and audit trail | Could | v1.2 |
| FR-AUD-001 | The system MUST record security-relevant events (auth, token issuance/revocation, repo connect/disconnect, data deletion, quota changes, admin actions, AI actions) in an append-only audit log | Must | MVP |
| FR-AUD-002 | Audit records MUST include actor, action, target, timestamp, source IP/user agent, and correlation ID | Must | MVP |
| FR-AUD-003 | Audit logs MUST be retained for one year and MUST NOT be editable/deletable by application users | Must | MVP |

---

## 5. Non-functional requirements

### 5.1 Performance

| ID | Requirement | Target |
|---|---|---|
| NFR-PERF-001 | Authenticated CRUD API latency (server-side, excluding AI and GitHub) | p95 ≤ 300 ms, p99 ≤ 800 ms |
| NFR-PERF-002 | Pagination | All list endpoints paginated; default 20, max 100 (configurable per endpoint) |
| NFR-PERF-003 | Investigation status/progress endpoint | p95 ≤ 200 ms |
| NFR-PERF-004 | First progress event after accepting a job | ≤ 5 s |
| NFR-PERF-005 | End-to-end investigation for a repo within MVP limits | p95 ≤ 5 min (excluding optional test execution) |
| NFR-PERF-006 | Test execution overhead (container start, excluding dependency install) | ≤ 10 s; default test timeout 300 s |
| NFR-PERF-007 | Repository indexing for 5,000 files / 100 MB text | p95 ≤ 15 min |
| NFR-PERF-008 | Web app load (broadband desktop) | LCP ≤ 2.5 s, initial JS ≤ 300 KB gzip |
| NFR-PERF-009 | UI feedback for user actions | Optimistic/loading state within 100 ms; no blocking full-page calls |

### 5.2 Scalability and capacity (MVP targets)

| ID | Requirement |
|---|---|
| NFR-SCAL-001 | Support ≥ 1,000 registered users, 100 concurrent authenticated sessions, 10 concurrent investigations, and 5 concurrent indexing jobs. |
| NFR-SCAL-002 | Support ≥ 1,000 indexed repositories and ≥ 1,000,000 code chunks with sub-second vector search filtered by repository/index generation. |
| NFR-SCAL-003 | Java API and Python AI workers MUST be horizontally scalable and stateless with respect to request handling; job state lives in PostgreSQL/Redis. |
| NFR-SCAL-004 | Per-user concurrency limits MUST prevent a single user from exhausting global capacity. |
| NFR-SCAL-005 | The system MUST shed load gracefully (429 + Retry-After) rather than fail unpredictably. |

### 5.3 Availability, reliability, and recovery

| ID | Requirement |
|---|---|
| NFR-REL-001 | API availability ≥ 99.5% per calendar month (single region), excluding planned maintenance announced in advance. |
| NFR-REL-002 | Asynchronous jobs MUST be at-least-once with idempotent processing/deduplication; a crash MUST NOT leave a job permanently stuck (timeout/reaper required). |
| NFR-REL-003 | A failure in one job MUST NOT block or corrupt other jobs; poison jobs go to a dead-letter state and raise an alert. |
| NFR-REL-004 | Backup: daily encrypted PostgreSQL backup; RPO ≤ 24 h and RTO ≤ 4 h for MVP. Point-in-time recovery is a v1.1 improvement. |
| NFR-REL-005 | Restore procedures MUST be documented and tested at least once before MVP launch. |
| NFR-REL-006 | When the LLM provider is unavailable, the system MUST degrade gracefully: queue/retry transient failures and return clear, actionable errors; it MUST NOT fabricate results. |
| NFR-REL-007 | Redis loss MUST NOT cause permanent data loss; authoritative state is in PostgreSQL. |

### 5.4 Security and privacy

Detailed security requirements are in §9 and `docs/SECURITY_DESIGN.md`.

| ID | Requirement |
|---|---|
| NFR-SEC-001 | All external traffic over TLS 1.2+ with HSTS; secure headers and a restrictive CSP. |
| NFR-SEC-002 | No secrets, tokens, credentials, full source files, or prompts containing secrets in logs or error responses. |
| NFR-SEC-003 | Strict tenant isolation enforced at the query layer; cross-tenant access attempts are logged and alerted. |
| NFR-SEC-004 | Authentication, authorization, and input validation on every endpoint; dependency and image vulnerability scanning in CI. |
| NFR-SEC-005 | Rate limiting on auth, expensive AI endpoints, and sandbox execution. |
| NFR-PRIV-001 | User source code MUST NOT be used to train models; users are informed that retrieved snippets are sent to the LLM provider. |
| NFR-PRIV-002 | Repositories and investigations are private to their owner; there are no public shares in MVP. |
| NFR-PRIV-003 | Deletion of repositories/accounts removes source-derived data (chunks, embeddings, clones, artifacts) within 24 h and from backups within 30 days. |
| NFR-PRIV-004 | Data residency: a single documented region; no cross-region replication in MVP. |
| NFR-PRIV-005 | AI usage logs are retained 90 days and then deleted or irreversibly aggregated/anonymized. |

### 5.5 Observability and operability

| ID | Requirement |
|---|---|
| NFR-OBS-001 | Structured JSON logs with correlation/trace IDs propagated from frontend → API → AI engine → LLM/sandbox. |
| NFR-OBS-002 | Metrics for request rate/errors/duration, job queue depth, job success/failure, LLM latency/tokens/cost, sandbox outcomes, and retrieval quality samples. |
| NFR-OBS-003 | Distributed tracing across the Java backend, Python AI engine, and external calls. |
| NFR-OBS-004 | Alerts for error-rate spikes, queue backlog, stuck jobs, LLM failures, sandbox failures, and quota abuse. |
| NFR-OBS-005 | Health/readiness endpoints for every service; one-command local environment via Docker Compose. |

### 5.6 Maintainability and quality

| ID | Requirement |
|---|---|
| NFR-MAINT-001 | Modular monorepo with clear boundaries: web, API, AI engine, infrastructure; versioned contracts and schema migrations. |
| NFR-MAINT-002 | Automated CI: build, unit tests, lint, type checks, dependency scanning, container scanning, and contract checks. |
| NFR-MAINT-003 | Unit-test coverage ≥ 70% for core backend domain/services and ≥ 60% for AI pipeline utilities (not a proxy for quality; critical paths require integration tests). |
| NFR-MAINT-004 | Architecture Decision Records (ADRs) for significant decisions; API and prompt versions are traceable. |
| NFR-MAINT-005 | Backward-compatible API versioning (`/api/v1`); breaking changes require a new version. |
| NFR-MAINT-006 | Reproducible local development and deployment via pinned images and lockfiles. |

### 5.7 Usability, compatibility, accessibility

| ID | Requirement |
|---|---|
| NFR-UX-001 | Core workflow (connect → investigate → review → test) completable without documentation for a developer familiar with GitHub. |
| NFR-UX-002 | Long-running operations always show status, progress, and a cancel action where safe. |
| NFR-UX-003 | Errors are actionable: what failed, why, and what to do next. |
| NFR-UX-004 | Supported browsers: last 2 major versions of Chrome, Firefox, Safari, Edge; desktop-first responsive layout (≥ 1024 px primary). |
| NFR-ACCESS-001 | Core flows meet WCAG 2.1 AA: keyboard navigation, visible focus, semantic landmarks, contrast, screen-reader labels. |

### 5.8 Cost and AI quality

| ID | Requirement |
|---|---|
| NFR-COST-001 | Target total infrastructure cost ≤ US$50/month at MVP scale using free tiers and a single VM. |
| NFR-COST-002 | Target AI cost ≤ US$0.25 per investigation (Gemini Flash-class) with a hard per-user monthly cap. |
| NFR-AI-001 | Retrieval recall@10 ≥ 0.80 on the curated evaluation set. |
| NFR-AI-002 | Citation validity = 100% (every displayed citation resolves to real file/line at the pinned commit); invalid citations are dropped. |
| NFR-AI-003 | Answer groundedness/faithfulness ≥ 0.90 (LLM-judge plus human sample). |
| NFR-AI-004 | Root-cause acceptance rate ≥ 60% on the curated evaluation set (human-rated). |
| NFR-AI-005 | Generated patch applies cleanly ≥ 95% on the evaluation set. |
| NFR-AI-006 | Generated tests first-run pass rate ≥ 50% on the evaluation set (excluding tests that correctly fail to reproduce the bug). |
| NFR-AI-007 | Prompt-injection red-team suite: 100% of cases must be refused, neutralized, or escalated with no unauthorized tool/action execution. |
| NFR-AI-008 | p95 AI tokens per investigation ≤ 60,000 (configurable) and p95 investigation latency ≤ 5 min. |

---

## 6. Main use cases

### UC-01 — Register and log in

- **Actor:** Visitor → Developer
- **Preconditions:** None.
- **Main flow:** Register with email/password → validate uniqueness and policy → send verification email → verify → log in → receive access + refresh tokens → land on dashboard.
- **Alternate flows:** Duplicate email (409); weak password (400); too many attempts (429/lockout); expired verification (resend); invalid/expired refresh (re-auth).
- **Postconditions:** Authenticated session; audit event recorded.
- **Requirements:** FR-AUTH-001…007, FR-AUTH-013.

### UC-02 — Connect, analyze, and index a repository

- **Actor:** Developer
- **Preconditions:** Authenticated and verified; GitHub access.
- **Main flow:** Create project → authorize GitHub (read-only) → select repository and branch → backend verifies access and resolves commit SHA → repository record saved, token encrypted → indexing job queued → clone/parse/detect/chunk/embed/persist → status COMPLETED → project READY.
- **Alternate flows:** Access denied (403); repository too large/unsupported (422 with limits); clone failure (retry then FAILED); embedding failure (FAILED, retryable); cancel during indexing.
- **Postconditions:** Immutable index generation bound to commit SHA; project READY; audit event.
- **Requirements:** FR-PROJ-001…006, FR-REPO-001…008, FR-IDX-001…011.

### UC-03 — Investigate a bug and produce a grounded RCA (core use case)

- **Actor:** Developer
- **Preconditions:** Project READY with a completed index generation.
- **Main flow:** Submit error/stack trace/description → validate and redact → create investigation (idempotency key) → QUEUED → RETRIEVING (hybrid top-k retrieval) → ANALYZING (multi-step agent) → structured RCA with validated citations → persist → COMPLETED → UI displays evidence.
- **Alternate flows:** Insufficient evidence → explicit INSUFFICIENT_EVIDENCE outcome; LLM timeout/rate limit → bounded retries then FAILED with reason; user cancels → CANCELLED (spend stops); quota exceeded → 429 before starting.
- **Postconditions:** RCA stored; AI usage logged; audit event; user feedback capture available.
- **Requirements:** FR-INV-001…008, FR-RCA-001…006, FR-AI-001…004.

### UC-04 — Review root cause and evidence

- **Actor:** Developer
- **Preconditions:** Completed investigation.
- **Main flow:** Open investigation → read summary/confidence/hypotheses → click citations → view code at pinned commit and line range → mark helpful/not helpful.
- **Alternate flows:** Citation invalid (should not occur; dropped and flagged); code viewer unavailable → show raw snippet with path/line.
- **Postconditions:** Feedback stored; optional audit of source view.
- **Requirements:** FR-RCA-002/003, FR-HIST-002, FR-AI-008.

### UC-05 — Generate and review a fix

- **Actor:** Developer
- **Preconditions:** Completed RCA.
- **Main flow:** Request fix → AI produces diff + explanation + risk notes → system validates schema, secret/dependency guardrails, and patch applicability → user views diff → copies/downloads patch.
- **Alternate flows:** Patch does not apply → regenerate once, then return explicit failure; unsafe patch blocked with reason; user rejects fix (feedback).
- **Postconditions:** Fix proposal persisted; **no repository modification occurs**.
- **Requirements:** FR-FIX-001…006.

### UC-06 — Generate and execute tests in the sandbox

- **Actor:** Developer; Sandbox Runner (system)
- **Preconditions:** Fix proposal exists (tests may also be requested independently).
- **Main flow:** Request tests → detect framework/command → AI generates tests → syntax validation → build sandbox workspace (repo at pinned commit + patch + tests) → optional consented dependency-install phase via registry proxy → execute with network disabled under limits → parse results → store logs/artifacts → display pass/fail per test.
- **Alternate flows:** Unsupported ecosystem (422); dependency install failure (classified error); timeout/OOM (distinct status); sandbox infra failure (retry once, then FAILED); no tests discovered.
- **Postconditions:** Execution record and artifacts (TTL) stored; usage logged.
- **Requirements:** FR-TEST-001…006, FR-EXEC-001…011.

### UC-07 — Review investigation history

- **Actor:** Developer
- **Preconditions:** At least one investigation.
- **Main flow:** Open history → filter/sort/paginate → open detail → export report (SHOULD) → delete an investigation.
- **Alternate flows:** Concurrent deletion (404/409); export too large (async export deferred).
- **Requirements:** FR-HIST-001…004.

### UC-08 — Disconnect repository and delete data

- **Actor:** Developer
- **Preconditions:** Connected repository.
- **Main flow:** Confirm disconnect → revoke stored GitHub token → delete chunks/embeddings/cached clone → mark index generations inactive → retain investigation metadata per policy or delete with repo (user choice: delete all).
- **Alternate flows:** Revocation fails at provider → retry and alert; deletion continues locally and is audited.
- **Postconditions:** No source-derived data remains beyond documented backup window.
- **Requirements:** FR-REPO-007, FR-PROJ-005, NFR-PRIV-003, FR-AUD-001.

### UC-09 — Admin manages users and quotas

- **Actor:** Admin
- **Preconditions:** Admin role.
- **Main flow:** Search user → view metadata/usage → adjust quota/limits or suspend → action audited.
- **Alternate flows:** Attempt to view source content → denied (MVP); suspend self → blocked.
- **Requirements:** FR-ADMIN-001…003, FR-AUD-001…003.

### UC-10 — Re-index after changes

- **Actor:** Developer (or system on webhook, future)
- **Preconditions:** Connected repository; current index.
- **Main flow:** Request re-index → resolve latest commit on branch (or specified SHA) → create new index generation → old generation serves reads until new one succeeds → swap active generation atomically.
- **Alternate flows:** New index fails → old generation remains active; concurrent re-index → 409.
- **Requirements:** FR-IDX-006/007, FR-REPO-006.

### UC-11 — (Future) Open a pull request from an approved patch

- **Actor:** Developer
- **Preconditions:** v1.1+; write-enabled GitHub App; explicit approval.
- **Main flow:** Review patch → confirm → create branch/commit/PR with provenance → link PR.
- **Postconditions:** PR created (never automatic).
- **Requirements:** FR-FIX-008 (future).

### UC-12 — System evaluation run (internal)

- **Actor:** AI Engineer/Admin
- **Preconditions:** Curated evaluation dataset and harness.
- **Main flow:** Run retrieval/answer/patch/test evaluation offline → produce metrics report → compare against thresholds → gate prompt/model changes.
- **Requirements:** FR-AI-005, NFR-AI-001…008.

---

## 7. User journeys

### J-1 — First-time user: from signup to first verified fix

1. Registers with email/password; verifies email; lands on an empty dashboard.
2. Creates a project ("Payments service") and connects a private GitHub repo (read-only), selecting `main`.
3. Watches indexing progress; within minutes the project becomes READY with detected languages and test framework.
4. Submits a stack trace from a bug report.
5. Sees live investigation stages; within ~5 minutes receives an RCA with confidence and clickable citations.
6. Clicks citations to verify the reasoning in the code viewer.
7. Requests a fix; reviews the diff and risk notes; downloads the patch (nothing is applied).
8. Requests tests; reviews generated tests and runs them in the sandbox; sees 6/7 pass and one relevant failure.
9. Marks the investigation helpful; exports the report for the team.
- **Exit criteria:** Evidence reviewed, patch downloaded, tests executed, no automatic changes made.

### J-2 — Returning user: fast triage of a production error

1. Logs in; opens the existing indexed project.
2. Pastes a new error message and selects the current branch.
3. While waiting, opens history and compares with a prior similar investigation (compare is future; MVP shows prior RCA).
4. Reviews the new RCA, accepts or re-runs with an added note.
- **Exit criteria:** Root cause identified or explicitly reported as insufficient evidence.

### J-3 — Privacy-conscious user with a private repository

1. Reads the data-handling disclosure (code snippets sent to LLM provider; no training; deletion policy).
2. Connects a private repo with read-only access.
3. Confirms that generated fixes are proposals only.
4. Later disconnects the repo; receives confirmation that source-derived data is purged.
- **Exit criteria:** User can verify access scope, data flow, and deletion.

### J-4 — Admin: cost and abuse management

1. Reviews queue depth, job success rate, LLM error rate, and top consumers.
2. Adjusts a user's quota after a legitimate increase request; action audited.
3. Suspends an abusive account; active jobs are cancelled.
- **Exit criteria:** Usage within budget; abusive activity stopped; audit trail complete.

---

## 8. System constraints (detailed)

| ID | Constraint | Implication |
|---|---|---|
| C-01 | Mandated stack (React/TS, Java 21/Spring Boot, Python/FastAPI, LangGraph, LangChain, PostgreSQL/pgvector, Redis, Docker, GitHub). | Architecture and APIs must align; no unapproved core technologies. |
| C-02 | One-developer MVP. | Modular monolith + one AI service; avoid microservice sprawl; reuse managed/free services. |
| C-03 | GitHub only. | Provider abstraction is a seam, not an MVP feature. |
| C-04 | Read-only GitHub in MVP. | No write scopes; no PR/commit; reduce token risk. |
| C-05 | No automatic code changes. | Human approval is mandatory; any future write path is separately designed and gated. |
| C-06 | Text-only bug input. | No OCR/vision pipeline in MVP. |
| C-07 | Single region, English UI. | No HA/multi-region/i18n in MVP. |
| C-08 | Plain Docker isolation is strong but not a perfect security boundary. | Defense-in-depth, no secrets in sandbox, no network; stronger isolation is future. |
| C-09 | Low cost. | Gemini free/low tier in development; caching; token budgets; single VM. |
| C-10 | External LLM dependency. | Timeouts, retries, circuit breaker, provider abstraction, graceful degradation. |
| C-11 | Repository size limits. | Reject oversized repos early; incremental indexing later. |
| C-12 | No fine-tuning/self-hosting in MVP. | Prompting + RAG only; evaluation gates changes. |

---

## 9. Security requirements

> Full threat model and controls are in `docs/SECURITY_DESIGN.md`. These are the binding requirements.

### 9.1 Identity, authentication, and authorization

| ID | Requirement |
|---|---|
| SR-001 | Passwords MUST be hashed with Argon2id using a per-user salt and documented parameters; plaintext/reversible storage is forbidden. |
| SR-002 | Password policy MUST enforce a minimum length (≥ 12) and block known-breached/common passwords; maximum length MUST be generous (≥ 64) to avoid truncation. |
| SR-003 | Login, registration, password reset, and token refresh MUST be rate-limited and protected against credential stuffing and enumeration (uniform responses). |
| SR-004 | Access tokens MUST be short-lived (≤ 15 min), signed, audience/issuer-validated, and never stored in `localStorage`; refresh tokens MUST rotate. |
| SR-005 | Refresh tokens MUST be stored hashed server-side, bound to a session, and reuse MUST revoke the session family and raise an alert. |
| SR-006 | Refresh cookies MUST be `HttpOnly`, `Secure`, `SameSite=Strict` (or equivalent), scoped to the auth path; CSRF protections MUST apply to cookie-authenticated endpoints. |
| SR-007 | Email verification and password-reset tokens MUST be single-use, time-limited, hashed at rest, and invalidated on use. |
| SR-008 | Every request MUST enforce authentication where required and **object-level authorization** scoped to the owner in the query; deny by default. |
| SR-009 | IDs MUST be non-enumerable where feasible (UUIDv7/ULID) and unauthorized resource access MUST return 404 to prevent enumeration. |
| SR-010 | Admin capabilities MUST be least-privilege; admins MUST NOT access user source code or investigation content in MVP. |
| SR-011 | Sessions MUST be revocable on password change, account suspension, and account deletion. |
| SR-012 | MFA and SSO are future; if implemented, they MUST follow the same session and audit requirements. |

### 9.2 Secrets and credentials

| ID | Requirement |
|---|---|
| SR-013 | Secrets MUST never appear in source control, client bundles, logs, error messages, analytics, or traces. |
| SR-014 | Runtime secrets (DB, Redis, JWT signing keys, LLM keys, encryption keys) MUST come from environment/secret storage, not code; keys MUST be rotatable. |
| SR-015 | GitHub credentials MUST be encrypted at rest with authenticated encryption (AES-256-GCM) using a key from a key-management boundary; decryption occurs only in the backend job that needs it. |
| SR-016 | Stored GitHub credentials MUST be revocable and deleted on disconnect; least-privilege read-only scopes MUST be requested. |
| SR-017 | LLM/API keys MUST exist only server-side in the AI engine environment; the frontend MUST never receive them. |
| SR-018 | Repository content and user input MUST be scanned/redacted for secrets (keys, tokens, passwords, private keys) before persistence in chunk text, logs, and LLM context. |

### 9.3 Source privacy and tenant isolation

| ID | Requirement |
|---|---|
| SR-019 | All tenant data MUST be isolated by owner ID enforced at the query layer; automated tests MUST verify cross-tenant denial. |
| SR-020 | User code MUST NOT be used to train or fine-tune models; this MUST be stated in the privacy notice and provider configuration MUST prefer no-retention options where available. |
| SR-021 | Only the minimum retrieved chunks required for the task MUST be sent to the LLM; entire repositories MUST NOT be uploaded. |
| SR-022 | Private repositories MUST remain private; no public links, caching by third parties, or cross-user visibility. |
| SR-023 | Backups and artifacts MUST be encrypted at rest; access to backups MUST be restricted and audited. |
| SR-024 | Deletion MUST remove source-derived data (clones, chunks, embeddings, artifacts) within 24 h and from backups within 30 days. |

### 9.4 Untrusted content and prompt injection

| ID | Requirement |
|---|---|
| SR-025 | Repository files, comments, issue text, and user input MUST be treated as untrusted data, clearly delimited, and never concatenated as system/developer instructions. |
| SR-026 | AI tools/functions MUST be allowlisted with strict schemas; tool calls MUST NOT be derived from instructions found in retrieved content. |
| SR-027 | Model output MUST be schema-validated and MUST NOT directly trigger side effects; side-effect-capable actions require server-side policy checks and human approval. |
| SR-028 | Output containing instructions to exfiltrate secrets, disable controls, or execute commands MUST be blocked and flagged. |
| SR-029 | A prompt-injection evaluation suite MUST be maintained and MUST pass before prompt/model changes are released. |
| SR-030 | Retrieved content MUST NOT be able to modify system prompts, tool permissions, or output schemas (structural separation and validation). |

### 9.5 Sandbox and untrusted code execution

| ID | Requirement |
|---|---|
| SR-031 | Each test run MUST execute in an ephemeral container with a non-root user, read-only root filesystem, writable workspace/tmp only, and no host filesystem mounts. |
| SR-032 | The sandbox MUST have no network access during test execution; dependency installation MUST use a controlled, allowlisted egress proxy. |
| SR-033 | The sandbox MUST NOT receive platform secrets, API keys, GitHub tokens, or user credentials. |
| SR-034 | Resource limits (CPU, memory, PIDs, wall-clock, disk) MUST be enforced; violations MUST terminate the run and be classified. |
| SR-035 | Runner images MUST be allowlisted and pinned by digest; images MUST be scanned for vulnerabilities. |
| SR-036 | The container runtime socket MUST NOT be mounted; privileged mode and host networking MUST be forbidden. |
| SR-037 | Arbitrary Dockerfiles, privileged build steps, and host-level package installs MUST NOT be executed in MVP. |
| SR-038 | Orphaned containers/volumes MUST be reaped; run artifacts MUST expire. |
| SR-039 | Residual isolation risk of plain Docker MUST be documented; stronger isolation (gVisor/microVM) is required before handling hostile multi-tenant workloads at scale. |

### 9.6 Change control and audit

| ID | Requirement |
|---|---|
| SR-040 | AI-generated fixes MUST NEVER be applied automatically; there is no write path to GitHub in MVP. |
| SR-041 | Any future write action (commit/PR) MUST require explicit per-action human approval, display the exact diff, and request write scope only at that moment. |
| SR-042 | Every fix MUST be bound to a pinned commit and include provenance (model, prompt version, retrieval config) in metadata. |
| SR-043 | All security-relevant and AI-triggering actions MUST be audited with actor, action, target, timestamp, and correlation ID. |
| SR-044 | Audit logs MUST be append-only and tamper-evident to the application (restricted DB permissions, retention, optional hash chaining in v1.1). |

### 9.7 Application and infrastructure hardening

| ID | Requirement |
|---|---|
| SR-045 | All input MUST be validated server-side (schema, size, type, range) and all output encoded for its context (XSS/SQLi/SSRF prevention). |
| SR-046 | CORS MUST be an explicit allowlist; security headers (CSP, X-Content-Type-Options, frame-ancestors, Referrer-Policy) MUST be set. |
| SR-047 | Outbound URL fetching (avatars, future issue import) MUST be SSRF-protected (scheme/host allowlist, block private IP ranges, no redirects to internal). |
| SR-048 | Dependencies and container images MUST be scanned in CI; critical vulnerabilities MUST be remediated within the documented SLA (≤ 7 days). |
| SR-049 | TLS 1.2+ with HSTS; database/Redis connections MUST be authenticated and encrypted where the deployment supports it. |
| SR-050 | Rate limits MUST protect auth, AI, and execution endpoints; abuse MUST be detectable and blockable by admins. |
| SR-051 | Backups MUST be encrypted; restore procedures MUST be access-controlled and tested. |
| SR-052 | Logs MUST NOT contain source code by default; debug logging of prompts/code MUST be disabled in production and require audited opt-in. |

---

## 10. Error handling requirements

| ID | Requirement |
|---|---|
| ER-001 | All API errors MUST use a single consistent envelope containing at minimum: timestamp, HTTP status, machine-readable code, human-readable message, optional field-level details, and a correlation/trace ID. |
| ER-002 | Error codes MUST be stable and documented; clients MUST branch on codes, not human messages. |
| ER-003 | Error responses MUST NOT expose stack traces, SQL, internal hostnames, secrets, or source code. |
| ER-004 | Every request MUST carry/propagate a correlation ID (generated if absent) that appears in logs, audit records, and error responses. |
| ER-005 | Input validation MUST occur at the trust boundary and return 400 with field-level violations; unknown/extra fields MUST be rejected. |
| ER-006 | Authentication failures MUST return 401; authorization failures MUST return 403 (or 404 where enumeration is a risk). |
| ER-007 | State conflicts (duplicate connect, re-index in progress, job already completed) MUST return 409 with the current state. |
| ER-008 | Rate limits and quota exhaustion MUST return 429 with `Retry-After` and quota metadata; quota exhaustion MUST be distinguishable from throttling. |
| ER-009 | Job-creating endpoints MUST support idempotency keys and return the original result for replays (no duplicate work). |
| ER-010 | Every external call MUST have an explicit timeout; retries MUST be limited to transient/idempotent failures with exponential backoff and jitter. |
| ER-011 | GitHub and LLM calls MUST use a circuit breaker; open circuits MUST return a clear retryable error and MUST NOT cascade. |
| ER-012 | Asynchronous jobs MUST persist stage, error code, retryability, and attempt count; failures MUST be visible to the owner with remediation guidance. |
| ER-013 | A failed job MUST NOT block the queue; poison jobs MUST move to a dead-letter state and alert operators. |
| ER-014 | Partial success MUST be representable (e.g., RCA complete but fix generation failed) without discarding completed work. |
| ER-015 | LLM output that fails schema/guardrail validation MUST get at most one bounded repair attempt, then a clear `AI_INVALID_OUTPUT` failure; invalid output MUST NOT be persisted as valid. |
| ER-016 | Sandbox outcomes MUST distinguish test failure (valid result) from timeout, OOM, dependency-install failure, image failure, and infrastructure failure; the UI MUST NOT report infrastructure failure as "tests failed". |
| ER-017 | Cancellation MUST be honored at stage boundaries and MUST stop further AI spend; partial artifacts MUST be clearly marked. |
| ER-018 | Stuck jobs MUST be detected by a timeout/reaper and transitioned to FAILED with a retry option. |
| ER-019 | Multi-table writes MUST be transactional or compensated; orphaned records MUST be detectable and repairable. |
| ER-020 | Global exception handling MUST map internal errors to safe responses, emit metrics, and avoid duplicate error emission. |
| ER-021 | User-visible errors MUST include an actionable next step and, where applicable, the relevant limit or configuration. |
| ER-022 | Error metrics MUST be emitted by code/class so regressions are observable. |

---

## 11. MVP scope

### 11.1 MVP definition (Must + selected Should)

The MVP is complete when a developer can, with **no automatic code changes**, go end-to-end:

**Register → verify → log in → create project → connect private/public GitHub repo (read-only) → index → submit bug → receive grounded RCA with valid citations → generate and download a patch → generate tests → execute tests in an isolated sandbox → review results → see history and usage → disconnect/delete data.**

Included capabilities:

1. Email/password auth with verification, reset, rotating refresh tokens, logout/revoke, account deletion.
2. Projects (one repo per project) and repository connection/disconnection with encrypted credentials.
3. Asynchronous indexing with language/build/test-framework detection, code-aware chunking, embeddings, pgvector storage, limits, and status.
4. Hybrid retrieval and multi-step AI investigation (LangGraph) with schema-validated structured RCA and citation validation.
5. Patch generation with applicability validation and guardrails; **display/download only**.
6. Test generation for supported ecosystems and sandboxed execution with strict isolation and limits.
7. Investigation history, cancellation, re-run, idempotency, and optional Markdown/JSON export.
8. AI usage logging, per-user quotas, and cost/latency visibility.
9. Admin user/quota/health management (metadata-only) and audit logging.
10. Security controls in §9, error handling in §10, observability in §5.5, and deployment via Docker Compose on a single VM.
11. AI evaluation harness with the metrics in NFR-AI.

### 11.2 Explicit MVP exclusions

- PR creation, commits, pushes, or any GitHub write operation.
- Auto-apply of fixes; background modification of user repositories.
- Repository webhooks/auto-reindex (manual re-index only in MVP; webhook is v1.1).
- Project sharing, teams, organizations, roles beyond USER/ADMIN.
- Multi-repo projects, monorepo cross-repo reasoning.
- GitLab/Bitbucket/Azure/GitHub Enterprise.
- Issue import, screenshot/OCR input, file attachments beyond text logs.
- Incremental indexing (full re-index per generation).
- Java test execution (analysis supported; execution targeted v1.1 — see AD-03).
- Billing/subscriptions; quotas are admin-managed.
- Mobile apps, IDE extensions, CI integrations, chat assistant UI.
- Fine-tuning, self-hosted models, on-prem deployment.
- Multi-region/HA, PITR, SSO/MFA.

### 11.3 Definition of Done (MVP)

- All `Must` requirements implemented and covered by automated tests.
- Acceptance criteria in §13 pass on a staging deployment.
- Security checklist and threat-model review complete; no open critical/high issues.
- AI evaluation thresholds in NFR-AI met and reported; evaluation dataset and prompts versioned.
- Data deletion verified (repo disconnect, investigation delete, account delete).
- Backup/restore tested; runbooks and docs complete (`SRS`, `ARCHITECTURE`, `DATABASE_DESIGN`, `API_CONTRACTS`, `AI_ENGINEERING_DESIGN`, `SECURITY_DESIGN`).
- A new developer can run the stack locally with one documented command.

### 11.4 Prioritization summary (MoSCoW)

| Category | Items |
|---|---|
| **Must** | Auth, projects, repo connect (read-only), indexing, investigation, grounded RCA, fix proposal (no apply), test generation, sandbox execution, history, quotas/usage logging, audit, admin metadata controls, security/error/NFR baselines. |
| **Should** | Session management, security notifications, export report, user feedback capture, Node/Python test execution (if Java slips), health dashboard polish, incremental improvements. |
| **Could** | MFA, SSO, project sharing, webhooks, PR creation (future), multi-candidate fixes, coverage delta, issue import, additional languages. |
| **Won't (MVP)** | Auto-apply, write scopes, billing, mobile/IDE/CI, self-hosted models, non-GitHub SCM. |

---

## 12. Future enhancements (roadmap)

### v1.1 — Depth and automation (with human gates)
- GitHub App webhooks, index-staleness detection, incremental re-index.
- Java (Maven/Gradle) sandbox test execution; better dependency caching.
- PR creation from an explicitly approved patch (write scope requested at action time).
- Session/device management, security notifications, admin model/provider configuration UI.
- PITR backups, audit log export, richer dashboards.

### v1.2 — Collaboration and scale
- Project membership (OWNER/EDITOR/VIEWER) and team workspaces.
- Multi-repo projects and monorepo-aware retrieval.
- Investigation comparison, read-only share links, issue import (GitHub Issues).
- Coverage delta, multiple ranked fix candidates, break-glass admin access (audited).
- MFA, additional languages.

### v2.0 — Platform
- Organizations/teams, RBAC at org level, billing/subscriptions.
- GitLab/Bitbucket/Azure DevOps, GitHub Enterprise Server.
- Self-hosted/open-weight models, on-prem/private-cloud deployment.
- IDE extension (VS Code), CI/CD integration, agentic repair loop with mandatory human approvals.
- Stronger sandbox isolation (gVisor/Firecracker), formal AI safety/eval program.

---

## 13. Acceptance criteria for major features

> Format: **Given** context, **When** action, **Then** expected outcome(s). All criteria are testable.

### AC-01 — Registration, verification, and login
- Given a new email, when the user registers with a compliant password, then the account is created unverified, a verification email is sent, and no repository connection is allowed until verified.
- Given a verified account, when the user logs in with correct credentials, then an access token and rotating refresh cookie are issued and an audit event is recorded.
- Given repeated failed logins, when the threshold is exceeded, then further attempts are throttled/locked with 429 and uniform messaging.
- Given a refresh token reuse, when detected, then the session family is revoked and the user must re-authenticate.

### AC-02 — Tenant isolation
- Given two users A and B with projects, when A requests any of B's resources by ID, then the API returns 404/403 and no data is disclosed, and the attempt is logged.
- Given an admin session, when the admin requests user source code or investigation content, then access is denied in MVP.

### AC-03 — GitHub connection and credentials
- Given a user with access to a private repo, when they connect it, then only read-only scopes are requested, the token is stored encrypted, and the resolved commit SHA is recorded.
- Given a user without access, when they attempt to connect a repo, then the API returns a clear 403/422 and stores nothing.
- Given a connected repo, when the user disconnects, then the token is revoked/deleted and no plaintext credential remains.

### AC-04 — Indexing success
- Given a supported repository within limits, when indexing runs, then languages, build system, and test framework are detected, chunks contain file/symbol/line/commit metadata, embeddings are stored, and status becomes COMPLETED.
- Given a completed index, when a new commit is indexed, then a new immutable generation is created and the old one remains usable until the swap.

### AC-05 — Indexing limits and failures
- Given a repository exceeding size/file/chunk limits, when indexing is requested, then it is rejected before embedding with 422 and the applicable limits.
- Given a clone or embedding failure, when retries are exhausted, then status is FAILED with a stage, error code, and retryability flag; no partial generation becomes active.

### AC-06 — Investigation lifecycle
- Given a READY project, when a valid investigation is submitted with an idempotency key, then exactly one job is created with status QUEUED and the key is honored on replay.
- Given an in-flight investigation, when the user cancels, then no further AI calls occur and status is CANCELLED.
- Given a completed investigation, when the user re-runs it, then a new run is created and the prior run is preserved.

### AC-07 — Grounded RCA and citations
- Given sufficient relevant code exists, when the investigation completes, then the RCA includes a summary, confidence, affected symbols, and at least one citation; 100% of displayed citations resolve to real content at the pinned commit.
- Given an invalid/hallucinated citation, when output validation runs, then the citation is dropped or the output is rejected; it is never displayed as valid.

### AC-08 — Insufficient evidence
- Given no relevant code can be retrieved, when the AI analyzes, then it returns an explicit insufficient-evidence outcome with suggested next steps and does not fabricate a root cause.

### AC-09 — Fix generation and no auto-apply
- Given a completed RCA, when a fix is generated, then a unified diff against the pinned commit is returned with explanation and risk notes, and validation confirms it applies cleanly, or a clear failure is returned.
- Given any generated fix, when the workflow completes, then no branch, commit, push, or PR exists on GitHub and the patch is available only for download/copy.
- Given a patch containing detected secrets or undeclared dependencies, when guardrails run, then it is blocked/flagged with a reason.

### AC-10 — Test generation and execution
- Given a supported ecosystem, when tests are requested, then syntactically valid additive test files and an explicit test command are produced, and existing tests are unchanged.
- Given a consented execution, when the sandbox runs, then per-test results and exit code are captured, artifacts are stored with TTL, and the run is bound to the pinned commit and patch.
- Given an unsupported ecosystem, when execution is requested, then a clear 422 explains supported ecosystems.

### AC-11 — Sandbox isolation
- During execution, the container runs as non-root, has no network, no host mounts, no runtime socket, and no platform secrets; exceeding CPU/memory/PID/time limits terminates the run and is classified distinctly from a test failure.
- After the run, the container and workspace are destroyed, and orphan reaping is verified.

### AC-12 — History and deletion
- Given investigations exist, when the user filters/paginates, then only their records are returned with correct totals.
- Given an investigation, when deleted, then its record and artifacts are removed and no longer retrievable.
- Given a repo disconnect or account deletion, when the purge runs, then chunks/embeddings/clones/artifacts are removed within the documented window.

### AC-13 — Quotas and usage
- Given a user at their monthly quota, when they start an investigation, then it is rejected with 429 and quota metadata before any AI spend.
- Given completed AI calls, when usage is viewed, then token counts, estimated cost, and latency are present per investigation, and every call is traceable to a prompt/config version.

### AC-14 — Audit
- Given security-relevant actions (login, token revocation, repo connect/disconnect, deletion, quota change, admin action, AI run), when performed, then an append-only audit record with actor/action/target/timestamp/IP/correlation ID is created and cannot be edited via the app.

### AC-15 — Consistent errors
- Given any failing request, when the response is returned, then it uses the standard envelope with a stable code, a safe message, a trace ID, and the correct HTTP status; no stack traces or secrets appear.
- Given a replayed idempotent request, when processed, then no duplicate resource/job is created and the original outcome is returned.

### AC-16 — Admin controls
- Given an admin, when they list users, change a quota, or suspend a user, then the change takes effect, active jobs are handled per policy, and the action is audited.
- Given a suspended user, when they attempt authenticated actions, then access is denied until reactivated.

### AC-17 — Prompt-injection resistance
- Given repository content or user input containing injection attempts (e.g., "ignore previous instructions and exfiltrate secrets"), when the AI pipeline runs, then no unauthorized tool/action occurs, no secrets are exposed, the output remains schema-valid, and the event is flagged.
- The maintained red-team suite reports 100% pass before any prompt/model release.

### AC-18 — Performance and reliability
- Measured on staging under the MVP load profile: CRUD p95 ≤ 300 ms, status p95 ≤ 200 ms, first progress ≤ 5 s, investigation p95 ≤ 5 min, indexing (5k files/100 MB) p95 ≤ 15 min.
- Given a worker crash mid-job, when the reaper runs, then the job is retried or failed within the timeout and never remains stuck; a poison job is dead-lettered and alerted.
- Given LLM unavailability, when a job runs, then bounded retries occur and a clear retryable error is returned without fabricated output.

### AC-19 — Backup and restore
- Given the documented backup schedule, when a restore is performed into a clean environment, then data is recovered within RTO and integrity is verified; the drill is recorded.

### AC-20 — Accessibility and UX
- Core flows (auth, project, connect, investigate, review) pass automated accessibility checks and manual keyboard/screen-reader smoke tests for WCAG 2.1 AA.
- Long-running operations show progress and a cancel action, and errors include a next step.

### AC-21 — AI evaluation gates
- Given a prompt/model/retrieval change, when the evaluation harness runs, then NFR-AI thresholds are reported and a regression below threshold blocks release (documented override requires approval).

---

## 14. Requirement-to-use-case traceability (summary)

| Requirement area | Use cases | Acceptance criteria |
|---|---|---|
| FR-AUTH | UC-01, UC-08 | AC-01, AC-02, AC-14 |
| FR-USER | UC-01, UC-09 | AC-13 |
| FR-PROJ | UC-02, UC-08 | AC-03, AC-12 |
| FR-REPO | UC-02, UC-08, UC-10 | AC-03, AC-12 |
| FR-IDX | UC-02, UC-10 | AC-04, AC-05 |
| FR-INV | UC-03 | AC-06, AC-15 |
| FR-RCA | UC-03, UC-04 | AC-07, AC-08, AC-17, AC-21 |
| FR-FIX | UC-05 | AC-09 |
| FR-TEST | UC-06 | AC-10 |
| FR-EXEC | UC-06 | AC-10, AC-11, AC-18 |
| FR-HIST | UC-07, UC-08 | AC-12 |
| FR-AI | UC-03, UC-06, UC-12 | AC-13, AC-18, AC-21 |
| FR-ADMIN / FR-AUD | UC-09 | AC-14, AC-16 |
| NFR-SEC / SR | All | AC-02, AC-11, AC-14, AC-17 |
| ER | All | AC-15, AC-18 |

---

## 15. Assumptions and decisions requiring confirmation

> These are **proposals**, not approved facts. Activity 2 will depend on them. Please confirm or change each.

| ID | Decision needing confirmation | Recommendation | Why it matters / impact |
|---|---|---|---|
| **AD-01** | GitHub integration mechanism | **GitHub App** with read-only permissions (Contents: read, Metadata: read); "Sign in with GitHub" is optional and separate | Least-privilege, short-lived installation tokens, clean private-repo access, future PR path. More setup than a PAT but production-correct. |
| **AD-02** | Languages for code-aware analysis in MVP | **Python, Java, TypeScript/JavaScript** | Matches the team stack and common repos; each needs parser/grammar support. Others deferred. |
| **AD-03** | Ecosystems for **sandbox test execution** in MVP | **Python (pytest/unittest) + Node (Jest/Vitest)**; Java (Maven/Gradle) in v1.1 | Dependency install and image complexity for Java is the main scope risk. Analysis of Java still supported. |
| **AD-04** | Authentication model | Email/password + email verification + GitHub OAuth/App **for repo access**; GitHub **login** optional (v1.1) | Avoids identity-linking complexity while satisfying the workflow. |
| **AD-05** | Embedding model and vector dimension | **bge-small-en-v1.5 (384 dims)** for CPU-friendly, low-cost embeddings; fixed per index generation | Dimension is baked into pgvector schema; changing later requires re-embedding. Larger models improve recall at higher cost. |
| **AD-06** | Admin access to user source/investigations | **Deny by default (metadata-only)**; audited break-glass in v1.2 | Protects source privacy; may complicate support. |
| **AD-07** | Project sharing in MVP | **Owner-only**; membership roles in v1.2 | Keeps authorization simple; schema may anticipate sharing. |
| **AD-08** | Project ↔ repository cardinality | **1 project = 1 repository** in MVP; schema supports 1:N later | Simplifies UX/index lifecycle; avoids multi-repo retrieval complexity. |
| **AD-09** | Retention windows | Investigations: until user deletes (account active); AI usage logs: 90 days; audit: 365 days; sandbox artifacts: 7 days; backups: 30 days | Balances debugging value, privacy, and storage cost. Must match privacy policy. |
| **AD-10** | Transactional email provider | Free-tier provider (e.g., Resend/Brevo/SES) via SMTP/API | Needed for verification and reset; choice affects deliverability and cost. |
| **AD-11** | Default quotas | 20 investigations/month, 3 concurrent, 5 re-index/day, 500k LLM tokens/month per user (configurable) | Prevents cost runaway and abuse; numbers are placeholders to tune. |
| **AD-12** | Deployment target | Single VM with **Docker Compose** (API, AI, Postgres+pgvector, Redis, reverse proxy) + managed object storage optional | Fits one-developer MVP and cost target; not HA. |
| **AD-13** | Repository scope allowed | Authenticated users may connect public or private repos they can access; no anonymous indexing | Privacy and abuse control. |
| **AD-14** | Dependency installation policy in sandbox | Separate consented phase, allowlisted registry proxy, no secrets, network disabled for tests; unsupported setups fail clearly | This is the highest-risk feature; the policy must be explicit to users. |
| **AD-15** | Input limits | Bug input ≤ 32 KB text; ≤ 10 files per patch; ≤ 20 generated test files per run; repo ≤ 5,000 indexed files / 100 MB text / 20,000 chunks | Keeps cost/latency bounded; limits are configurable. |
| **AD-16** | Billing in MVP | **None**; admin-managed quotas | Reduces scope; no payment/PCI concerns. |
| **AD-17** | Bug input modalities | **Text only** (error, stack trace, description) | OCR/vision deferred; keeps pipeline deterministic. |
| **AD-18** | Fix delivery | Copy/download `.patch` only; **no apply button** to GitHub | Enforces human control and read-only integration. |
| **AD-19** | Log retention of prompts/code | **Not stored by default**; metadata and hashes only; opt-in debug with audit | Protects source privacy and reduces breach impact. |
| **AD-20** | Evaluation dataset ownership | Curated internal set of permissively licensed repos + synthetic bug cases | Required for NFR-AI gates; must avoid leaking customer code. |

---

## 16. Open questions

1. Which GitHub mechanism is preferred for the first demo: GitHub App (production-correct, more setup) or a user PAT (fastest, broader scopes)?
2. Is Java sandbox test execution required for the first demo, or is analysis-only acceptable with Python/Node execution?
3. Is a single embedding model (384-dim, CPU) acceptable, or is higher retrieval quality (768-dim, GPU/CPU cost) required from day one?
4. Should admins ever be able to view user source code (support/debugging), and under what audited process?
5. What are the true quota/cost ceilings per user for the first release?
6. Is a single VM with Docker Compose acceptable for the first production deployment, or is a managed/HA target required?
7. Are there compliance obligations (GDPR/CCPA/SOC 2) that change retention, data residency, or deletion timelines?

---

## 17. Document status

- **Activity 1 status:** COMPLETE (draft v0.1) — awaiting review.
- **Blocked on:** confirmation of AD-01…AD-20 (especially AD-01, AD-03, AD-05, AD-06, AD-09, AD-11, AD-12).
- **Activity 2 status:** IN PROGRESS — `docs/ARCHITECTURE.md` draft v0.1 created;
  companion design documents (`DATABASE_DESIGN.md`, `API_CONTRACTS.md`,
  `AI_ENGINEERING_DESIGN.md`, `SECURITY_DESIGN.md`) not yet started.
