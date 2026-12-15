from fastapi import APIRouter, Depends, status

from app.api.deps import require_internal_api_key
from app.core.config import Settings, get_settings
from app.schemas.repository import (
    FilesResponse,
    IngestAcceptedResponse,
    IngestRequest,
    IngestionState,
    ParsedFilesResponse,
)
from app.services.ingestion import IngestionService

router = APIRouter(
    prefix="/api/v1/repositories",
    tags=["repositories"],
    dependencies=[Depends(require_internal_api_key)],
)


def get_ingestion_service(
    settings: Settings = Depends(get_settings),
) -> IngestionService:
    return IngestionService(settings)


@router.post(
    "/{repository_id}/ingest",
    response_model=IngestAcceptedResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Start repository ingestion",
)
async def ingest_repository(
    repository_id: str,
    payload: IngestRequest,
    service: IngestionService = Depends(get_ingestion_service),
) -> IngestAcceptedResponse:
    state = service.start_ingestion(
        repository_id=repository_id,
        repository_url=payload.repository_url,
        branch=payload.branch,
    )
    return IngestAcceptedResponse(
        repository_id=state.repository_id,
        status=state.status,
        message=state.message or "Ingestion queued",
    )


@router.get(
    "/{repository_id}/ingestion-status",
    response_model=IngestionState,
    summary="Get ingestion status",
)
async def ingestion_status(
    repository_id: str,
    service: IngestionService = Depends(get_ingestion_service),
) -> IngestionState:
    return service.get_status(repository_id)


@router.get(
    "/{repository_id}/files",
    response_model=FilesResponse,
    summary="List discovered repository files",
)
async def repository_files(
    repository_id: str,
    service: IngestionService = Depends(get_ingestion_service),
) -> FilesResponse:
    files = service.get_files(repository_id)
    return FilesResponse(repository_id=repository_id, files=files)


@router.get(
    "/{repository_id}/parsed-files",
    response_model=ParsedFilesResponse,
    summary="List parsed repository files",
)
async def repository_parsed_files(
    repository_id: str,
    service: IngestionService = Depends(get_ingestion_service),
) -> ParsedFilesResponse:
    files = service.get_parsed_files(repository_id)
    return ParsedFilesResponse(repository_id=repository_id, files=files)
