"""Pydantic schemas for repository ingestion, discovery, and parsing.

All models use camelCase aliases on the wire (the internal Python attributes
stay snake_case) so the FastAPI contract matches the rest of the platform.
"""

from datetime import datetime, timezone
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator
from pydantic.alias_generators import to_camel

IngestionStatus = Literal["QUEUED", "RUNNING", "COMPLETED", "FAILED", "CANCELLED"]
IngestionStage = Literal[
    "QUEUED", "CLONING", "DISCOVERING", "PARSING", "COMPLETED", "FAILED"
]
FileProcessingStatus = Literal["PENDING", "PARSED", "UNSUPPORTED", "FAILED"]


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class ApiModel(BaseModel):
    model_config = ConfigDict(
        alias_generator=to_camel,
        populate_by_name=True,
        extra="ignore",
    )


class SymbolInfo(ApiModel):
    """A language symbol (class, method, function, field, ...)."""

    name: str
    type: str
    start_line: int = Field(ge=1)
    end_line: int = Field(ge=1)
    parent: str | None = None
    extends: list[str] = Field(default_factory=list)
    implements: list[str] = Field(default_factory=list)
    modifiers: list[str] = Field(default_factory=list)
    return_type: str | None = None
    parameters: list[str] = Field(default_factory=list)
    methods: list["SymbolInfo"] = Field(default_factory=list)
    constructors: list["SymbolInfo"] = Field(default_factory=list)
    fields: list["SymbolInfo"] = Field(default_factory=list)
    children: list["SymbolInfo"] = Field(default_factory=list)


class ParsedFile(ApiModel):
    """Structured metadata produced for a single source file."""

    file_path: str
    language: str
    package: str | None = None
    module_name: str | None = None
    imports: list[str] = Field(default_factory=list)
    exports: list[str] = Field(default_factory=list)
    symbols: list[SymbolInfo] = Field(default_factory=list)
    processing_status: FileProcessingStatus = "PARSED"
    content_hash: str | None = None
    size_bytes: int | None = None
    line_count: int | None = None
    error: str | None = None
    content: str | None = None


class DiscoveredFile(ApiModel):
    """Metadata collected for a discovered, supported source file."""

    file_path: str
    extension: str
    language: str
    size_bytes: int
    content_hash: str
    processing_status: FileProcessingStatus = "PENDING"


class IngestionStats(ApiModel):
    files_discovered: int = 0
    files_parsed: int = 0
    files_unsupported: int = 0
    files_failed: int = 0
    files_skipped: int = 0
    total_bytes: int = 0


class IngestionState(ApiModel):
    repository_id: str
    repository_url: str | None = None
    branch: str | None = None
    commit_sha: str | None = None
    status: IngestionStatus = "QUEUED"
    stage: IngestionStage = "QUEUED"
    progress_percent: int = Field(default=0, ge=0, le=100)
    message: str | None = None
    error: str | None = None
    created_at: datetime = Field(default_factory=_utc_now)
    started_at: datetime | None = None
    completed_at: datetime | None = None
    stats: IngestionStats = Field(default_factory=IngestionStats)


class IngestRequest(ApiModel):
    repository_url: str = Field(min_length=1, max_length=2048)
    branch: str = Field(default="main", min_length=1, max_length=200)

    @field_validator("branch")
    @classmethod
    def validate_branch_value(cls, value: str) -> str:
        # Git branch names must not be interpreted as command-line options and
        # must not be able to escape the repository namespace.
        if value.startswith("-"):
            raise ValueError("branch must not start with '-'")
        if ".." in value or value.startswith("/") or value.endswith("/"):
            raise ValueError("branch contains an invalid path segment")
        allowed = set("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789._/-")
        if any(character not in allowed for character in value):
            raise ValueError("branch contains invalid characters")
        return value

    @field_validator("repository_url")
    @classmethod
    def validate_repository_url_value(cls, value: str) -> str:
        if " " in value or "\n" in value or "\r" in value or "\t" in value:
            raise ValueError("repositoryUrl must not contain whitespace")
        return value


class IngestAcceptedResponse(ApiModel):
    repository_id: str
    status: IngestionStatus
    message: str


class FilesResponse(ApiModel):
    repository_id: str
    files: list[DiscoveredFile] = Field(default_factory=list)


class ParsedFilesResponse(ApiModel):
    repository_id: str
    files: list[ParsedFile] = Field(default_factory=list)
