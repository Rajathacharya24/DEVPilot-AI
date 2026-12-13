from fastapi import APIRouter, Depends

from app.core.config import Settings, get_settings
from app.schemas.health import InfoResponse

router = APIRouter(prefix="/api/v1", tags=["info"])


@router.get("/info", response_model=InfoResponse, summary="Service information")
async def info(settings: Settings = Depends(get_settings)) -> InfoResponse:
    return InfoResponse(
        service=settings.app_name,
        version=settings.app_version,
        status="running",
    )
