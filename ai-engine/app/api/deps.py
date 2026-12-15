import hmac

from fastapi import Depends, Header

from app.core.config import Settings, get_settings
from app.core.exceptions import UnauthorizedError


async def require_internal_api_key(
    x_internal_api_key: str | None = Header(
        default=None, alias="X-Internal-Api-Key"
    ),
    settings: Settings = Depends(get_settings),
) -> None:
    """Protect internal AI engine routes with a shared secret header."""

    expected = settings.internal_api_key
    if (
        not x_internal_api_key
        or not expected
        or not hmac.compare_digest(x_internal_api_key, expected)
    ):
        raise UnauthorizedError("Missing or invalid internal API key")
