"""Secure repository ingestion pipeline (background processing)."""

import base64
import logging
import os
import re
import shutil
import subprocess
import tempfile
import threading
from datetime import datetime, timezone
from pathlib import Path

from app.core.config import Settings
from app.core.exceptions import (
    DevPilotError,
    IngestionConflictError,
    IngestionNotFoundError,
    InvalidBranchError,
    RepositoryUnavailableError,
)
from app.schemas.repository import (
    DiscoveredFile,
    IngestionState,
    IngestionStats,
    ParsedFile,
)
from app.services.discovery import discover_repository_files
from app.services.parsing import parse_source
from app.services.store import IngestionStore
from app.utils.repository_url import (
    validate_github_repository_url,
    validate_repository_id,
)
from app.utils.validation import is_valid_branch_name

logger = logging.getLogger(__name__)

_START_LOCK = threading.Lock()
_CREDENTIAL_URL_PATTERN = re.compile(r"(https?://)[^@\s/]+@")

_BRANCH_ERROR_MARKERS = (
    "remote branch",
    "couldn't find remote ref",
    "remote ref does not exist",
    "not found in upstream",
    "no such remote branch",
)

_UNAVAILABLE_ERROR_MARKERS = (
    "repository not found",
    "not found",
    "authentication failed",
    "could not read username",
    "could not read password",
    "terminal prompts disabled",
    "unable to access",
    "could not resolve host",
    "early eof",
    "connection reset",
    "connection refused",
    "ssl",
    "returned error",
)


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _sanitize_git_output(value: str, token: str | None = None) -> str:
    sanitized = value or ""
    if token:
        sanitized = sanitized.replace(token, "***")
    sanitized = _CREDENTIAL_URL_PATTERN.sub(r"\1***@", sanitized)
    return " ".join(sanitized.split())[:500]


def _build_git_environment(settings: Settings) -> dict[str, str]:
    environment = os.environ.copy()
    environment.update(
        {
            "GIT_TERMINAL_PROMPT": "0",
            "GIT_ASKPASS": "/bin/false",
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_LFS_SKIP_SMUDGE": "1",
        }
    )

    # Optional private-repository support. The token is passed through git's
    # configuration environment (never the URL, argv, logs, or metadata).
    if settings.github_token:
        credentials = base64.b64encode(
            f"x-access-token:{settings.github_token}".encode("utf-8")
        ).decode("ascii")
        environment["GIT_CONFIG_COUNT"] = "1"
        environment["GIT_CONFIG_KEY_0"] = (
            "http.https://github.com/.extraheader"
        )
        environment["GIT_CONFIG_VALUE_0"] = (
            f"Authorization: Basic {credentials}"
        )
    else:
        environment.pop("GIT_CONFIG_COUNT", None)
        environment.pop("GIT_CONFIG_KEY_0", None)
        environment.pop("GIT_CONFIG_VALUE_0", None)

    return environment


def _classify_clone_failure(stderr: str, branch: str) -> DevPilotError:
    lowered = _sanitize_git_output(stderr).lower()
    if any(marker in lowered for marker in _BRANCH_ERROR_MARKERS):
        return InvalidBranchError(
            f"Branch '{branch}' was not found in the repository"
        )
    if any(marker in lowered for marker in _UNAVAILABLE_ERROR_MARKERS):
        return RepositoryUnavailableError(
            "Repository is unavailable or not accessible; it may not exist "
            "or may be private"
        )
    return RepositoryUnavailableError("Failed to clone repository")


def clone_repository(
    repository_url: str,
    branch: str,
    workspace: Path,
    settings: Settings,
) -> str:
    """Clone a repository into an isolated workspace and return the commit SHA.

    All git invocations use argument lists (never a shell), disable prompts,
    submodule/local transports, and redirects, and enforce a timeout.
    """

    if not is_valid_branch_name(branch):
        raise InvalidBranchError("branch contains invalid characters")

    environment = _build_git_environment(settings)

    command = [
        "git",
        "-c",
        "core.symlinks=false",
        "-c",
        "core.hooksPath=/dev/null",
        "-c",
        "protocol.file.allow=never",
        "-c",
        "protocol.ssh.allow=never",
        "-c",
        "protocol.git.allow=never",
        "-c",
        "protocol.ext.allow=never",
        "-c",
        "http.followRedirects=false",
        "clone",
        "--depth",
        "1",
        "--no-tags",
        "--single-branch",
        "--branch",
        branch,
        "--",
        repository_url,
        str(workspace),
    ]

    try:
        clone_result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=settings.clone_timeout_seconds,
            check=False,
            env=environment,
            cwd=str(workspace.parent),
        )
    except subprocess.TimeoutExpired as exception:
        raise RepositoryUnavailableError(
            "Repository clone timed out"
        ) from exception
    except OSError as exception:
        raise RepositoryUnavailableError(
            "Git is unavailable on the AI engine host"
        ) from exception

    if clone_result.returncode != 0:
        logger.warning(
            "git clone failed for %s (exit code %s)",
            repository_url,
            clone_result.returncode,
        )
        raise _classify_clone_failure(clone_result.stderr, branch)

    try:
        revision_result = subprocess.run(
            [
                "git",
                "-c",
                "core.hooksPath=/dev/null",
                "-C",
                str(workspace),
                "rev-parse",
                "HEAD",
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=settings.clone_timeout_seconds,
            check=False,
            env=environment,
            cwd=str(workspace.parent),
        )
    except subprocess.TimeoutExpired as exception:
        raise RepositoryUnavailableError(
            "Unable to resolve repository commit"
        ) from exception
    except OSError as exception:
        raise RepositoryUnavailableError(
            "Git is unavailable on the AI engine host"
        ) from exception

    commit_sha = revision_result.stdout.strip()
    if revision_result.returncode != 0 or not re.fullmatch(
        r"[0-9a-fA-F]{7,64}", commit_sha
    ):
        raise RepositoryUnavailableError(
            "Unable to resolve repository commit"
        )

    return commit_sha.lower()


class IngestionService:
    """Coordinates background ingestion and exposes persisted results."""

    def __init__(
        self,
        settings: Settings,
        store: IngestionStore | None = None,
    ) -> None:
        self.settings = settings
        self.store = store or IngestionStore(settings)

    def start_ingestion(
        self,
        repository_id: str,
        repository_url: str,
        branch: str,
    ) -> IngestionState:
        safe_repository_id = validate_repository_id(repository_id)
        normalized_url = validate_github_repository_url(repository_url)

        if not is_valid_branch_name(branch):
            raise InvalidBranchError("branch contains invalid characters")

        with _START_LOCK:
            existing = self.store.load_state(safe_repository_id)
            if existing is not None and existing.status in {"QUEUED", "RUNNING"}:
                raise IngestionConflictError(
                    "An ingestion is already in progress for this repository"
                )

            self.store.reset_results(safe_repository_id)
            state = IngestionState(
                repository_id=safe_repository_id,
                repository_url=normalized_url,
                branch=branch,
                status="QUEUED",
                stage="QUEUED",
                progress_percent=0,
                message="Ingestion queued",
            )
            self.store.save_state(state)

        worker = threading.Thread(
            target=self._run_ingestion,
            args=(state,),
            name=f"ingestion-{safe_repository_id}",
            daemon=True,
        )
        worker.start()
        return state.model_copy(deep=True)

    def get_status(self, repository_id: str) -> IngestionState:
        safe_repository_id = validate_repository_id(repository_id)
        state = self.store.load_state(safe_repository_id)
        if state is None:
            raise IngestionNotFoundError(
                "No ingestion found for this repository"
            )
        return state

    def get_files(self, repository_id: str) -> list[DiscoveredFile]:
        safe_repository_id = validate_repository_id(repository_id)
        if self.store.load_state(safe_repository_id) is None:
            raise IngestionNotFoundError(
                "No ingestion found for this repository"
            )
        return self.store.load_files(safe_repository_id)

    def get_parsed_files(self, repository_id: str) -> list[ParsedFile]:
        safe_repository_id = validate_repository_id(repository_id)
        if self.store.load_state(safe_repository_id) is None:
            raise IngestionNotFoundError(
                "No ingestion found for this repository"
            )
        return self.store.load_parsed_files(safe_repository_id)

    def _save_state(self, state: IngestionState) -> None:
        self.store.save_state(state)

    def _run_ingestion(self, state: IngestionState) -> None:
        workspace: Path | None = None
        succeeded = False
        try:
            state.status = "RUNNING"
            state.stage = "CLONING"
            state.progress_percent = 5
            state.message = "Cloning repository"
            state.started_at = _utc_now()
            self._save_state(state)

            workspace = Path(
                tempfile.mkdtemp(
                    prefix="devpilot-repo-",
                    dir=str(self.settings.workspace_base_dir()),
                )
            )
            commit_sha = clone_repository(
                state.repository_url or "",
                state.branch or "main",
                workspace,
                self.settings,
            )
            state.commit_sha = commit_sha

            state.stage = "DISCOVERING"
            state.progress_percent = 35
            state.message = "Discovering source files"
            self._save_state(state)

            discovery = discover_repository_files(workspace, self.settings)
            files = discovery.files
            state.stats = IngestionStats(
                files_discovered=len(files),
                files_skipped=discovery.skipped,
                total_bytes=sum(item.size_bytes for item in files),
            )
            self.store.save_files(state.repository_id, files)

            state.stage = "PARSING"
            state.progress_percent = 60
            state.message = "Parsing source files"
            self._save_state(state)

            parsed_files: list[ParsedFile] = []
            total_files = len(files)

            for index, discovered in enumerate(files):
                parsed = self._parse_discovered_file(workspace, discovered)
                parsed_files.append(parsed)
                discovered.processing_status = parsed.processing_status

                if parsed.processing_status == "PARSED":
                    state.stats.files_parsed += 1
                elif parsed.processing_status == "UNSUPPORTED":
                    state.stats.files_unsupported += 1
                elif parsed.processing_status == "FAILED":
                    state.stats.files_failed += 1

                if index % 10 == 9 or index == total_files - 1:
                    state.progress_percent = 60 + int(
                        35 * (index + 1) / max(total_files, 1)
                    )
                    self._save_state(state)

            self.store.save_files(state.repository_id, files)
            self.store.save_parsed_files(state.repository_id, parsed_files)
            succeeded = True
        except DevPilotError as exception:
            state.status = "FAILED"
            state.stage = "FAILED"
            state.message = "Repository ingestion failed"
            state.error = exception.message
        except Exception as exception:  # noqa: BLE001 - background safety boundary
            logger.error(
                "Unexpected ingestion failure for repository %s (%s)",
                state.repository_id,
                type(exception).__name__,
            )
            state.status = "FAILED"
            state.stage = "FAILED"
            state.message = "Repository ingestion failed"
            state.error = "An unexpected error occurred during ingestion"
        finally:
            if workspace is not None and not self.settings.keep_workspaces:
                shutil.rmtree(workspace, ignore_errors=True)

        # Persist the terminal state only after workspace cleanup so callers
        # observing COMPLETED/FAILED can rely on temporary files being gone.
        if succeeded:
            state.status = "COMPLETED"
            state.stage = "COMPLETED"
            state.progress_percent = 100
            state.message = "Repository ingestion completed"
        state.completed_at = _utc_now()
        self._save_state(state)

    def _parse_discovered_file(
        self, workspace: Path, discovered: DiscoveredFile
    ) -> ParsedFile:
        file_path = workspace / discovered.file_path
        try:
            raw_bytes = file_path.read_bytes()
            content = raw_bytes.decode("utf-8")
        except (OSError, UnicodeDecodeError):
            return ParsedFile(
                file_path=discovered.file_path,
                language=discovered.language,
                processing_status="FAILED",
                content_hash=discovered.content_hash,
                size_bytes=discovered.size_bytes,
                error="Unable to read source file as UTF-8 text",
            )

        parsed = parse_source(
            discovered.file_path, discovered.language, content
        )
        parsed.content_hash = discovered.content_hash
        parsed.size_bytes = discovered.size_bytes
        return parsed
