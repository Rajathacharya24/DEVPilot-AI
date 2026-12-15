"""Filesystem-backed persistence for repository ingestion metadata."""

import json
import os
import tempfile
import threading
from pathlib import Path
from typing import Any

from app.core.config import Settings
from app.schemas.repository import DiscoveredFile, IngestionState, ParsedFile
from app.utils.repository_url import validate_repository_id

_IO_LOCK = threading.RLock()


class IngestionStore:
    """Stores ingestion state, discovered files, and parsed files as JSON."""

    STATE_FILE = "state.json"
    FILES_FILE = "files.json"
    PARSED_FILES_FILE = "parsed_files.json"

    def __init__(self, settings: Settings) -> None:
        self._base_dir = settings.repository_data_dir
        self._base_dir.mkdir(parents=True, exist_ok=True)

    def _repository_dir(self, repository_id: str) -> Path:
        safe_id = validate_repository_id(repository_id)
        repository_dir = (self._base_dir / safe_id).resolve()
        base = self._base_dir.resolve()
        if not repository_dir.is_relative_to(base):
            raise ValueError("repository id escapes the data directory")
        repository_dir.mkdir(parents=True, exist_ok=True)
        return repository_dir

    def _write_json(self, path: Path, payload: Any) -> None:
        with _IO_LOCK:
            path.parent.mkdir(parents=True, exist_ok=True)
            handle = tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                dir=path.parent,
                delete=False,
            )
            temp_path = Path(handle.name)
            try:
                json.dump(payload, handle, ensure_ascii=True)
                handle.flush()
                os.fsync(handle.fileno())
                handle.close()
                os.replace(temp_path, path)
            finally:
                if not handle.closed:
                    handle.close()
                if temp_path.exists():
                    temp_path.unlink(missing_ok=True)

    def _read_json(self, path: Path) -> Any | None:
        with _IO_LOCK:
            if not path.is_file():
                return None
            try:
                with path.open("r", encoding="utf-8") as handle:
                    return json.load(handle)
            except (OSError, json.JSONDecodeError):
                return None

    def save_state(self, state: IngestionState) -> None:
        path = self._repository_dir(state.repository_id) / self.STATE_FILE
        self._write_json(path, state.model_dump(mode="json"))

    def load_state(self, repository_id: str) -> IngestionState | None:
        path = self._repository_dir(repository_id) / self.STATE_FILE
        payload = self._read_json(path)
        if payload is None:
            return None
        try:
            return IngestionState.model_validate(payload)
        except ValueError:
            return None

    def save_files(
        self, repository_id: str, files: list[DiscoveredFile]
    ) -> None:
        path = self._repository_dir(repository_id) / self.FILES_FILE
        self._write_json(
            path, [item.model_dump(mode="json") for item in files]
        )

    def load_files(self, repository_id: str) -> list[DiscoveredFile]:
        path = self._repository_dir(repository_id) / self.FILES_FILE
        payload = self._read_json(path)
        if not isinstance(payload, list):
            return []
        files: list[DiscoveredFile] = []
        for item in payload:
            try:
                files.append(DiscoveredFile.model_validate(item))
            except ValueError:
                continue
        return files

    def save_parsed_files(
        self, repository_id: str, files: list[ParsedFile]
    ) -> None:
        path = self._repository_dir(repository_id) / self.PARSED_FILES_FILE
        self._write_json(
            path, [item.model_dump(mode="json") for item in files]
        )

    def load_parsed_files(self, repository_id: str) -> list[ParsedFile]:
        path = self._repository_dir(repository_id) / self.PARSED_FILES_FILE
        payload = self._read_json(path)
        if not isinstance(payload, list):
            return []
        files: list[ParsedFile] = []
        for item in payload:
            try:
                files.append(ParsedFile.model_validate(item))
            except ValueError:
                continue
        return files

    def reset_results(self, repository_id: str) -> None:
        directory = self._repository_dir(repository_id)
        with _IO_LOCK:
            for filename in (self.FILES_FILE, self.PARSED_FILES_FILE):
                (directory / filename).unlink(missing_ok=True)
