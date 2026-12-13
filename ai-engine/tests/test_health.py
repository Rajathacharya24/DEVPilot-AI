from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health_returns_expected_payload() -> None:
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "UP",
        "service": "devpilot-ai-engine",
    }


def test_info_returns_expected_payload() -> None:
    response = client.get("/api/v1/info")

    assert response.status_code == 200
    assert response.json() == {
        "service": "DevPilot AI Engine",
        "version": "1.0.0",
        "status": "running",
    }


def test_unknown_route_returns_not_found() -> None:
    response = client.get("/api/v1/does-not-exist")

    assert response.status_code == 404
