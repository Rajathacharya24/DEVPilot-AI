import tempfile
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

DEFAULT_SUPPORTED_EXTENSIONS = (
    ".java,.py,.js,.jsx,.ts,.tsx,.sql,.json,.yaml,.yml,.xml,.md,.markdown"
)

DEFAULT_EXCLUDED_DIRECTORIES = (
    "node_modules,.git,target,dist,build,__pycache__,.venv,venv,env,"
    "virtualenv,.idea,.gradle,out,coverage,.next,.nuxt,vendor,bin,obj"
)

DEFAULT_EXCLUDED_FILE_NAMES = (
    "package-lock.json,yarn.lock,pnpm-lock.yaml,poetry.lock,Pipfile.lock,"
    "composer.lock,Gemfile.lock,Cargo.lock,go.sum"
)

DEFAULT_EXCLUDED_GLOBS = (
    "*.min.js,*.min.css,*.map,*.generated.*,*_pb2.py,*.class,*.jar,*.war,"
    "*.png,*.jpg,*.jpeg,*.gif,*.ico,*.pdf,*.zip,*.tar,*.gzip,*.gz,"
    "*.woff,*.woff2,*.ttf,*.eot,*.so,*.dll,*.dylib,*.exe"
)


def _split_csv(value: str) -> list[str]:
    return [item.strip() for item in value.split(",") if item.strip()]


class Settings(BaseSettings):
    """Application settings loaded from environment variables and .env."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_name: str = "DevPilot AI Engine"
    app_version: str = "1.0.0"
    environment: str = "development"
    host: str = "0.0.0.0"
    port: int = 8000
    cors_origins: str = "http://localhost:5173,http://localhost:8080"
    http_timeout_seconds: float = 10.0

    # Shared secret required by the internal ingestion API. The Spring Boot
    # backend sends it as the X-Internal-Api-Key header. Override in every
    # non-development environment.
    internal_api_key: str = "change-me-in-development"

    # Directory used to persist ingestion metadata. The cloned source tree is
    # never kept after ingestion unless explicitly requested.
    data_dir: str = "./data"
    workspace_dir: str | None = None
    keep_workspaces: bool = False

    # Optional token used only for future private repository support. It is
    # never logged and never stored in ingestion metadata.
    github_token: str | None = None

    max_repository_size_bytes: int = 100 * 1024 * 1024
    max_files: int = 5000
    max_file_size_bytes: int = 1024 * 1024
    clone_timeout_seconds: float = 120.0

    supported_extensions: str = DEFAULT_SUPPORTED_EXTENSIONS
    excluded_directories: str = DEFAULT_EXCLUDED_DIRECTORIES
    excluded_file_names: str = DEFAULT_EXCLUDED_FILE_NAMES
    excluded_globs: str = DEFAULT_EXCLUDED_GLOBS

    @property
    def cors_origin_list(self) -> list[str]:
        return _split_csv(self.cors_origins)

    @property
    def supported_extension_set(self) -> frozenset[str]:
        return frozenset(item.lower() for item in _split_csv(self.supported_extensions))

    @property
    def excluded_directory_set(self) -> frozenset[str]:
        return frozenset(item.lower() for item in _split_csv(self.excluded_directories))

    @property
    def excluded_file_name_set(self) -> frozenset[str]:
        return frozenset(item.lower() for item in _split_csv(self.excluded_file_names))

    @property
    def excluded_glob_list(self) -> list[str]:
        return [item.lower() for item in _split_csv(self.excluded_globs)]

    @property
    def repository_data_dir(self) -> Path:
        return Path(self.data_dir).expanduser().resolve() / "repositories"

    def workspace_base_dir(self) -> Path:
        if self.workspace_dir:
            base = Path(self.workspace_dir).expanduser().resolve()
        else:
            base = Path(tempfile.gettempdir()).resolve()
        base.mkdir(parents=True, exist_ok=True)
        return base


@lru_cache
def get_settings() -> Settings:
    return Settings()
