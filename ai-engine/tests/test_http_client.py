import httpx
import pytest

from app.core.exceptions import ExternalServiceError
from app.services.http_client import HttpServiceClient


async def test_get_json_returns_parsed_payload() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert str(request.url) == "http://ai-engine.local/health"
        return httpx.Response(200, json={"status": "UP"})

    transport = httpx.MockTransport(handler)

    async with HttpServiceClient(
        "http://ai-engine.local", transport=transport
    ) as client:
        payload = await client.get_json("/health")

    assert payload == {"status": "UP"}


async def test_get_json_raises_for_unreachable_service() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("connection refused", request=request)

    transport = httpx.MockTransport(handler)

    async with HttpServiceClient(
        "http://ai-engine.local", transport=transport
    ) as client:
        with pytest.raises(ExternalServiceError, match="unreachable"):
            await client.get_json("/health")


async def test_get_json_raises_for_error_status() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(503, json={"detail": "down"})

    transport = httpx.MockTransport(handler)

    async with HttpServiceClient(
        "http://ai-engine.local", transport=transport
    ) as client:
        with pytest.raises(ExternalServiceError, match="HTTP 503"):
            await client.get_json("/health")
