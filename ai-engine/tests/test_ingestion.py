import base64
import shutil
import subprocess
import threading
import time
from pathlib import Path

import pytest

from app.core.exceptions import (
    IngestionConflictError,
    IngestionNotFoundError,
    InvalidBranchError,
    InvalidRepositoryIdError,
    InvalidRepositoryUrlError,
    RepositoryUnavailableError,
)
from app.services.ingestion import (
    IngestionService,
    _build_git_environment,
    _sanitize_git_output,
    clone_repository,
)


def _wait_for_terminal(service: IngestionService, repository_id: str, timeout: float = 5.0):
    deadline = time.time() + timeout
    state = service.get_status(repository_id)
    while time.time() < deadline:
        state = service.get_status(repository_id)
        if state.status in {"COMPLETED", "FAILED", "CANCELLED"}:
            return state
        time.sleep(0.01)
    raise AssertionError(f"Ingestion did not finish in time: {state}")


def _fake_clone(
    source_repo: Path,
    *,
    calls: list | None = None,
    started: threading.Event | None = None,
    release: threading.Event | None = None,
    error: Exception | None = None,
    commit_sha: str = "b" * 40,
):
    def fake(repository_url, branch, workspace, settings):
        if calls is not None:
            calls.append(
                {
                    "repository_url": repository_url,
                    "branch": branch,
                    "workspace": workspace,
                    "settings": settings,
                }
            )
        if started is not None:
            started.set()
        if release is not None:
            assert release.wait(timeout=5), "test never released fake clone"
        if error is not None:
            raise error
        shutil.copytree(source_repo, workspace, dirs_exist_ok=True)
        return commit_sha

    return fake


def test_rejects_invalid_url_branch_and_repository_id_before_cloning(
    make_settings, monkeypatch
):
    calls = []

    def fail_clone(*args, **kwargs):
        calls.append(args)
        raise AssertionError("clone must not be called for invalid input")

    monkeypatch.setattr("app.services.ingestion.clone_repository", fail_clone)
    service = IngestionService(make_settings())

    with pytest.raises(InvalidRepositoryUrlError):
        service.start_ingestion(
            "repo-1", "http://127.0.0.1/internal/repo", "main"
        )
    with pytest.raises(InvalidRepositoryUrlError):
        service.start_ingestion("repo-1", "https://gitlab.com/acme/repo", "main")
    with pytest.raises(InvalidBranchError):
        service.start_ingestion(
            "repo-1", "https://github.com/acme/repo", "bad..branch"
        )
    with pytest.raises(InvalidRepositoryIdError):
        service.start_ingestion(
            "../repo-1", "https://github.com/acme/repo", "main"
        )
    assert calls == []


def test_full_ingestion_pipeline_persists_structured_metadata(
    populated_repo, make_settings, monkeypatch
):
    settings = make_settings()
    calls = []
    monkeypatch.setattr(
        "app.services.ingestion.clone_repository",
        _fake_clone(populated_repo, calls=calls, commit_sha="c" * 40),
    )
    service = IngestionService(settings)

    accepted = service.start_ingestion(
        "repo-123", "https://github.com/acme/sample-repo", "main"
    )
    assert accepted.repository_id == "repo-123"
    assert accepted.status in {"QUEUED", "RUNNING"}

    state = _wait_for_terminal(service, "repo-123")
    assert state.status == "COMPLETED"
    assert state.stage == "COMPLETED"
    assert state.progress_percent == 100
    assert state.commit_sha == "c" * 40
    assert state.repository_url == "https://github.com/acme/sample-repo.git"
    assert state.branch == "main"
    assert state.error is None
    assert state.stats.files_discovered == 7
    assert state.stats.files_parsed == 5
    assert state.stats.files_unsupported == 2
    assert state.stats.files_failed == 0
    assert state.stats.files_skipped > 0
    assert state.stats.total_bytes > 0

    assert len(calls) == 1
    assert calls[0]["repository_url"] == "https://github.com/acme/sample-repo.git"
    assert calls[0]["branch"] == "main"
    workspace = calls[0]["workspace"]
    assert workspace.parent == Path(settings.workspace_dir)
    assert list(Path(settings.workspace_dir).iterdir()) == []

    files = service.get_files("repo-123")
    assert len(files) == 7
    statuses = {file.processing_status for file in files}
    assert statuses == {"PARSED", "UNSUPPORTED"}
    assert all(len(file.content_hash) == 64 for file in files)

    parsed_files = service.get_parsed_files("repo-123")
    by_path = {file.file_path: file for file in parsed_files}
    java_file = by_path[
        "src/main/java/com/example/appointment/AppointmentService.java"
    ]
    assert java_file.processing_status == "PARSED"
    assert java_file.package == "com.example.appointment"
    assert java_file.symbols[0].name == "AppointmentService"
    assert java_file.symbols[0].methods[0].name == "createAppointment"
    assert java_file.content is None

    markdown_file = by_path["README.md"]
    assert markdown_file.processing_status == "UNSUPPORTED"
    assert markdown_file.content == (
        "# Sample Repository\n\nFixture repository used by the DevPilot AI engine tests.\n"
    )


def test_unavailable_repository_marks_ingestion_failed_and_cleans_workspace(
    make_settings, monkeypatch, tmp_path
):
    settings = make_settings()
    monkeypatch.setattr(
        "app.services.ingestion.clone_repository",
        _fake_clone(
            tmp_path,
            error=RepositoryUnavailableError(
                "Repository is unavailable or not accessible; it may not exist or may be private"
            ),
        ),
    )
    service = IngestionService(settings)
    service.start_ingestion("repo-missing", "https://github.com/acme/missing", "main")

    state = _wait_for_terminal(service, "repo-missing")
    assert state.status == "FAILED"
    assert state.stage == "FAILED"
    assert state.error is not None
    assert "unavailable" in state.error.lower()
    assert state.completed_at is not None
    assert list(Path(settings.workspace_dir).iterdir()) == []


def test_invalid_branch_marks_ingestion_failed(make_settings, monkeypatch, tmp_path):
    settings = make_settings()
    monkeypatch.setattr(
        "app.services.ingestion.clone_repository",
        _fake_clone(
            tmp_path,
            error=InvalidBranchError(
                "Branch 'does-not-exist' was not found in the repository"
            ),
        ),
    )
    service = IngestionService(settings)
    service.start_ingestion(
        "repo-branch", "https://github.com/acme/repo", "does-not-exist"
    )

    state = _wait_for_terminal(service, "repo-branch")
    assert state.status == "FAILED"
    assert state.error is not None
    assert "does-not-exist" in state.error


def test_oversized_repository_marks_ingestion_failed_and_cleans_workspace(
    populated_repo, make_settings, monkeypatch
):
    settings = make_settings(max_files=2)
    monkeypatch.setattr(
        "app.services.ingestion.clone_repository",
        _fake_clone(populated_repo),
    )
    service = IngestionService(settings)
    service.start_ingestion("repo-large", "https://github.com/acme/large", "main")

    state = _wait_for_terminal(service, "repo-large")
    assert state.status == "FAILED"
    assert state.error is not None
    assert "exceeds" in state.error
    assert list(Path(settings.workspace_dir).iterdir()) == []


def test_rejects_concurrent_ingestion_for_same_repository(
    populated_repo, make_settings, monkeypatch
):
    settings = make_settings()
    started = threading.Event()
    release = threading.Event()
    monkeypatch.setattr(
        "app.services.ingestion.clone_repository",
        _fake_clone(
            populated_repo, started=started, release=release
        ),
    )
    service = IngestionService(settings)
    service.start_ingestion("repo-busy", "https://github.com/acme/repo", "main")
    assert started.wait(timeout=2)

    with pytest.raises(IngestionConflictError):
        service.start_ingestion(
            "repo-busy", "https://github.com/acme/repo", "main"
        )

    release.set()
    state = _wait_for_terminal(service, "repo-busy")
    assert state.status == "COMPLETED"


def test_status_lookup_for_unknown_repository_raises_not_found(make_settings):
    service = IngestionService(make_settings())
    with pytest.raises(IngestionNotFoundError):
        service.get_status("missing-repo")
    with pytest.raises(IngestionNotFoundError):
        service.get_files("missing-repo")
    with pytest.raises(IngestionNotFoundError):
        service.get_parsed_files("missing-repo")


def test_github_token_is_not_persisted_or_placed_in_urls(
    populated_repo, make_settings, monkeypatch
):
    settings = make_settings(github_token="super-secret-token")
    calls = []
    monkeypatch.setattr(
        "app.services.ingestion.clone_repository",
        _fake_clone(populated_repo, calls=calls),
    )
    service = IngestionService(settings)
    service.start_ingestion("repo-token", "https://github.com/acme/repo", "main")
    assert _wait_for_terminal(service, "repo-token").status == "COMPLETED"

    assert "super-secret-token" not in calls[0]["repository_url"]
    for path in Path(settings.data_dir).rglob("*"):
        if path.is_file():
            assert "super-secret-token" not in path.read_text(encoding="utf-8")


def test_git_environment_uses_header_and_redacts_outputs(make_settings):
    settings = make_settings(github_token="secret-token-value")
    environment = _build_git_environment(settings)

    assert environment["GIT_TERMINAL_PROMPT"] == "0"
    assert environment["GIT_CONFIG_COUNT"] == "1"
    assert "Authorization: Basic" in environment["GIT_CONFIG_VALUE_0"]
    expected = base64.b64encode(b"x-access-token:secret-token-value").decode("ascii")
    assert expected in environment["GIT_CONFIG_VALUE_0"]
    assert "secret-token-value" not in environment["GIT_CONFIG_KEY_0"]

    sanitized = _sanitize_git_output(
        "fatal: https://user:secret-token-value@github.com/a/b secret-token-value",
        token="secret-token-value",
    )
    assert "secret-token-value" not in sanitized
    assert "***" in sanitized


class _CompletedProcess:
    def __init__(self, returncode=0, stdout="", stderr=""):
        self.returncode = returncode
        self.stdout = stdout
        self.stderr = stderr


def test_clone_repository_uses_safe_git_arguments(make_settings, monkeypatch, tmp_path):
    settings = make_settings()
    workspace = tmp_path / "clone"
    workspace.mkdir()
    commands = []

    def fake_run(command, **kwargs):
        commands.append((command, kwargs))
        if "clone" in command:
            return _CompletedProcess(returncode=0)
        return _CompletedProcess(returncode=0, stdout="a" * 40 + "\n")

    monkeypatch.setattr(subprocess, "run", fake_run)
    sha = clone_repository(
        "https://github.com/acme/repo.git",
        "feature/test",
        workspace,
        settings,
    )

    assert sha == "a" * 40
    clone_command, clone_kwargs = commands[0]
    assert isinstance(clone_command, list)
    assert clone_command[0] == "git"
    assert "clone" in clone_command
    assert "--depth" in clone_command
    assert clone_command[clone_command.index("--branch") + 1] == "feature/test"
    assert clone_command[clone_command.index("--") + 1] == "https://github.com/acme/repo.git"
    assert "protocol.file.allow=never" in clone_command
    assert "protocol.ssh.allow=never" in clone_command
    assert "http.followRedirects=false" in clone_command
    assert clone_kwargs["timeout"] == settings.clone_timeout_seconds
    assert clone_kwargs["env"]["GIT_TERMINAL_PROMPT"] == "0"
    assert "shell" not in clone_kwargs


def test_clone_repository_maps_git_failures(make_settings, monkeypatch, tmp_path):
    settings = make_settings()
    workspace = tmp_path / "clone"
    workspace.mkdir()

    monkeypatch.setattr(
        subprocess,
        "run",
        lambda *args, **kwargs: _CompletedProcess(
            returncode=128,
            stderr="fatal: Remote branch missing not found in upstream origin",
        ),
    )
    with pytest.raises(InvalidBranchError):
        clone_repository(
            "https://github.com/acme/repo.git", "missing", workspace, settings
        )

    monkeypatch.setattr(
        subprocess,
        "run",
        lambda *args, **kwargs: _CompletedProcess(
            returncode=128,
            stderr="fatal: repository 'https://github.com/acme/repo.git/' not found",
        ),
    )
    with pytest.raises(RepositoryUnavailableError):
        clone_repository(
            "https://github.com/acme/repo.git", "main", workspace, settings
        )

    def timeout(*args, **kwargs):
        raise subprocess.TimeoutExpired(cmd="git", timeout=1)

    monkeypatch.setattr(subprocess, "run", timeout)
    with pytest.raises(RepositoryUnavailableError, match="timed out"):
        clone_repository(
            "https://github.com/acme/repo.git", "main", workspace, settings
        )
