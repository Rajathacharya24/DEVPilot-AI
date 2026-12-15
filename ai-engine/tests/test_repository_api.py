import shutil
import threading
import time

import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.main import app

HEADERS = {"X-Internal-Api-Key": "test-internal-key"}


def _fake_clone(source_repo, *, started=None, release=None, commit_sha="d" * 40):
    def fake(repository_url, branch, workspace, settings):
        if started is not None:
            started.set()
        if release is not None:
            assert release.wait(timeout=5)
        shutil.copytree(source_repo, workspace, dirs_exist_ok=True)
        return commit_sha

    return fake


@pytest.fixture
def api_client(make_settings, populated_repo, monkeypatch):
    settings = make_settings()
    app.dependency_overrides[get_settings] = lambda: settings
    monkeypatch.setattr(
        "app.services.ingestion.clone_repository",
        _fake_clone(populated_repo),
    )
    client = TestClient(app)
    yield client, settings
    app.dependency_overrides.clear()


def _wait_for_status(client, repository_id, headers=HEADERS, timeout=5.0):
    deadline = time.time() + timeout
    response = client.get(
        f"/api/v1/repositories/{repository_id}/ingestion-status",
        headers=headers,
    )
    while time.time() < deadline:
        response = client.get(
            f"/api/v1/repositories/{repository_id}/ingestion-status",
            headers=headers,
        )
        if response.status_code == 200 and response.json()["status"] in {
            "COMPLETED",
            "FAILED",
            "CANCELLED",
        }:
            return response
        time.sleep(0.01)
    raise AssertionError(f"Ingestion did not finish: {response.json()}")


def test_repository_routes_require_internal_api_key(api_client):
    client, _ = api_client
    repository_id = "repo-auth"
    requests = [
        client.post(
            f"/api/v1/repositories/{repository_id}/ingest",
            json={
                "repositoryUrl": "https://github.com/acme/sample",
                "branch": "main",
            },
        ),
        client.get(f"/api/v1/repositories/{repository_id}/ingestion-status"),
        client.get(f"/api/v1/repositories/{repository_id}/files"),
        client.get(f"/api/v1/repositories/{repository_id}/parsed-files"),
        client.get(
            f"/api/v1/repositories/{repository_id}/ingestion-status",
            headers={"X-Internal-Api-Key": "wrong-key"},
        ),
    ]
    for response in requests:
        assert response.status_code == 401
        assert response.json()["error"] == "UnauthorizedError"


def test_ingest_status_files_and_parsed_files_round_trip(api_client):
    client, settings = api_client
    repository_id = "repo-api-1"

    response = client.post(
        f"/api/v1/repositories/{repository_id}/ingest",
        headers=HEADERS,
        json={
            "repositoryUrl": "https://github.com/acme/sample-repo",
            "branch": "main",
        },
    )
    assert response.status_code == 202
    payload = response.json()
    assert payload["repositoryId"] == repository_id
    assert payload["status"] in {"QUEUED", "RUNNING"}
    assert payload["message"]

    status_response = _wait_for_status(client, repository_id)
    assert status_response.status_code == 200
    status_payload = status_response.json()
    assert status_payload["repositoryId"] == repository_id
    assert status_payload["status"] == "COMPLETED"
    assert status_payload["stage"] == "COMPLETED"
    assert status_payload["progressPercent"] == 100
    assert status_payload["commitSha"] == "d" * 40
    assert status_payload["stats"]["filesDiscovered"] == 7
    assert status_payload["stats"]["filesParsed"] == 5
    assert status_payload["stats"]["filesUnsupported"] == 2
    assert status_payload["repositoryUrl"] == (
        "https://github.com/acme/sample-repo.git"
    )

    files_response = client.get(
        f"/api/v1/repositories/{repository_id}/files", headers=HEADERS
    )
    assert files_response.status_code == 200
    files_payload = files_response.json()
    assert files_payload["repositoryId"] == repository_id
    assert len(files_payload["files"]) == 7
    sample_file = next(
        item
        for item in files_payload["files"]
        if item["filePath"].endswith("AppointmentService.java")
    )
    assert sample_file["language"] == "java"
    assert sample_file["extension"] == ".java"
    assert sample_file["processingStatus"] == "PARSED"
    assert len(sample_file["contentHash"]) == 64

    parsed_response = client.get(
        f"/api/v1/repositories/{repository_id}/parsed-files", headers=HEADERS
    )
    assert parsed_response.status_code == 200
    parsed_payload = parsed_response.json()
    assert parsed_payload["repositoryId"] == repository_id
    parsed_by_path = {
        item["filePath"]: item for item in parsed_payload["files"]
    }
    java_parsed = parsed_by_path[
        "src/main/java/com/example/appointment/AppointmentService.java"
    ]
    assert java_parsed["processingStatus"] == "PARSED"
    assert java_parsed["package"] == "com.example.appointment"
    assert java_parsed["symbols"][0]["name"] == "AppointmentService"
    assert java_parsed["symbols"][0]["type"] == "class"
    assert java_parsed["symbols"][0]["methods"][0]["name"] == "createAppointment"
    assert java_parsed["symbols"][0]["methods"][0]["startLine"] > 0

    python_parsed = parsed_by_path["src/services/appointment_service.py"]
    assert python_parsed["moduleName"] == "src.services.appointment_service"
    assert python_parsed["symbols"][0]["name"] == "AppointmentService"

    typescript_parsed = parsed_by_path["src/web/service.ts"]
    assert typescript_parsed["language"] == "typescript"
    assert typescript_parsed["exports"]
    assert any(
        symbol["type"] == "interface"
        for symbol in typescript_parsed["symbols"]
    )

    readme = parsed_by_path["README.md"]
    assert readme["processingStatus"] == "UNSUPPORTED"
    assert readme["content"].startswith("# Sample Repository")


def test_ingest_validates_inputs_and_repository_id(api_client):
    client, _ = api_client

    bad_url = client.post(
        "/api/v1/repositories/repo-bad-url/ingest",
        headers=HEADERS,
        json={"repositoryUrl": "http://localhost/org/repo", "branch": "main"},
    )
    assert bad_url.status_code == 400
    assert bad_url.json()["error"] == "InvalidRepositoryUrlError"

    bad_branch = client.post(
        "/api/v1/repositories/repo-bad-branch/ingest",
        headers=HEADERS,
        json={
            "repositoryUrl": "https://github.com/acme/repo",
            "branch": "-c evil",
        },
    )
    assert bad_branch.status_code == 422

    bad_id = client.post(
        "/api/v1/repositories/bad.id/ingest",
        headers=HEADERS,
        json={
            "repositoryUrl": "https://github.com/acme/repo",
            "branch": "main",
        },
    )
    assert bad_id.status_code == 400
    assert bad_id.json()["error"] == "InvalidRepositoryIdError"

    missing = client.get(
        "/api/v1/repositories/does-not-exist/ingestion-status",
        headers=HEADERS,
    )
    assert missing.status_code == 404
    assert missing.json()["error"] == "IngestionNotFoundError"


def test_ingestion_runs_in_background_and_conflicts_when_running(
    make_settings, populated_repo, monkeypatch
):
    settings = make_settings()
    app.dependency_overrides[get_settings] = lambda: settings
    started = threading.Event()
    release = threading.Event()
    monkeypatch.setattr(
        "app.services.ingestion.clone_repository",
        _fake_clone(populated_repo, started=started, release=release),
    )
    client = TestClient(app)
    repository_id = "repo-background"
    try:
        response = client.post(
            f"/api/v1/repositories/{repository_id}/ingest",
            headers=HEADERS,
            json={
                "repositoryUrl": "https://github.com/acme/sample-repo",
                "branch": "main",
            },
        )
        # The POST returns while the clone is still blocked in the background.
        assert response.status_code == 202
        assert started.wait(timeout=2)

        status_response = client.get(
            f"/api/v1/repositories/{repository_id}/ingestion-status",
            headers=HEADERS,
        )
        assert status_response.status_code == 200
        assert status_response.json()["status"] == "RUNNING"

        conflict = client.post(
            f"/api/v1/repositories/{repository_id}/ingest",
            headers=HEADERS,
            json={
                "repositoryUrl": "https://github.com/acme/sample-repo",
                "branch": "main",
            },
        )
        assert conflict.status_code == 409
        assert conflict.json()["error"] == "IngestionConflictError"

        release.set()
        completed = _wait_for_status(client, repository_id)
        assert completed.json()["status"] == "COMPLETED"
    finally:
        release.set()
        app.dependency_overrides.clear()
