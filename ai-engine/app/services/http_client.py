from types import TracebackType
from typing import Any

import httpx

from app.core.exceptions import ExternalServiceError


class HttpServiceClient:
    """Reusable async HTTPX client for calls to other DevPilot services.

    This module is intentionally generic: it does not know about any specific
    service contract and can be reused when the AI engine needs to call the
    backend or another internal API.
    """

    def __init__(
        self,
        base_url: str,
        *,
        timeout_seconds: float = 10.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._client = httpx.AsyncClient(
            base_url=base_url.rstrip("/"),
            timeout=httpx.Timeout(timeout_seconds),
            transport=transport,
            headers={"Accept": "application/json"},
        )

    async def get_json(self, path: str, **kwargs: Any) -> dict[str, Any]:
        try:
            response = await self._client.get(path, **kwargs)
            response.raise_for_status()
        except httpx.HTTPStatusError as exception:
            raise ExternalServiceError(
                f"Upstream service returned HTTP {exception.response.status_code}"
            ) from exception
        except httpx.HTTPError as exception:
            raise ExternalServiceError("Upstream service is unreachable") from exception

        try:
            payload = response.json()
        except ValueError as exception:
            raise ExternalServiceError("Upstream service returned invalid JSON") from exception

        if not isinstance(payload, dict):
            raise ExternalServiceError("Upstream service returned an unexpected payload")

        return payload

    async def close(self) -> None:
        await self._client.aclose()

    async def __aenter__(self) -> "HttpServiceClient":
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        await self.close()
