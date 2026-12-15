"""Secure repository file discovery."""

import fnmatch
import hashlib
import os
from dataclasses import dataclass, field
from pathlib import Path

from app.core.config import Settings
from app.core.exceptions import RepositoryLimitExceededError
from app.schemas.repository import DiscoveredFile

LANGUAGE_BY_EXTENSION: dict[str, str] = {
    ".java": "java",
    ".py": "python",
    ".js": "javascript",
    ".jsx": "javascript",
    ".ts": "typescript",
    ".tsx": "typescript",
    ".sql": "sql",
    ".json": "json",
    ".yaml": "yaml",
    ".yml": "yaml",
    ".xml": "xml",
    ".md": "markdown",
    ".markdown": "markdown",
}

SUPPORTED_LANGUAGES = frozenset(LANGUAGE_BY_EXTENSION.values())


def detect_language(extension: str) -> str:
    """Return the programming language for an extension, or ``unknown``."""

    return LANGUAGE_BY_EXTENSION.get(extension.lower(), "unknown")


@dataclass
class DiscoveryResult:
    files: list[DiscoveredFile] = field(default_factory=list)
    skipped: int = 0
    total_bytes: int = 0
    total_candidates: int = 0


def _is_excluded_name(name: str, excluded_names: frozenset[str]) -> bool:
    return name.lower() in excluded_names


def _is_excluded_glob(relative_path: str, name: str, globs: list[str]) -> bool:
    lowered_path = relative_path.lower()
    lowered_name = name.lower()
    return any(
        fnmatch.fnmatch(lowered_name, pattern)
        or fnmatch.fnmatch(lowered_path, pattern)
        for pattern in globs
    )


def _read_supported_content(
    path: Path, max_file_size_bytes: int
) -> bytes | None:
    """Read a file only when it is text-like and within the per-file limit."""

    try:
        size = path.stat().st_size
        if size > max_file_size_bytes:
            return None
        data = path.read_bytes()
    except OSError:
        return None

    if b"\x00" in data[:8192]:
        return None
    try:
        data.decode("utf-8")
    except UnicodeDecodeError:
        return None
    return data


def discover_repository_files(
    workspace: Path, settings: Settings
) -> DiscoveryResult:
    """Walk a cloned workspace and return metadata for supported source files.

    The walker never follows symlinks, always resolves paths and verifies they
    remain inside the workspace, applies configured exclusions, skips binary
    and oversized files, and enforces repository file-count/size limits.
    """

    workspace_root = workspace.resolve()
    if not workspace_root.is_dir():
        raise RepositoryLimitExceededError("Repository workspace is missing")

    supported_extensions = settings.supported_extension_set
    excluded_dirs = settings.excluded_directory_set
    excluded_names = settings.excluded_file_name_set
    excluded_globs = settings.excluded_glob_list

    result = DiscoveryResult()

    for current_dir, dirnames, filenames in os.walk(
        workspace_root, topdown=True, followlinks=False
    ):
        current_path = Path(current_dir)

        try:
            if not current_path.resolve().is_relative_to(workspace_root):
                dirnames[:] = []
                continue
        except OSError:
            dirnames[:] = []
            continue

        retained_dirs: list[str] = []
        for dirname in sorted(dirnames):
            candidate = current_path / dirname
            if candidate.is_symlink():
                result.skipped += 1
                continue
            if dirname.lower() in excluded_dirs:
                result.skipped += 1
                continue
            retained_dirs.append(dirname)
        dirnames[:] = retained_dirs

        for filename in sorted(filenames):
            file_path = current_path / filename

            if file_path.is_symlink():
                result.skipped += 1
                continue

            try:
                if not file_path.is_file():
                    result.skipped += 1
                    continue
                resolved = file_path.resolve(strict=True)
            except OSError:
                result.skipped += 1
                continue

            # Defense in depth against symlink or traversal escapes.
            if not resolved.is_relative_to(workspace_root):
                result.skipped += 1
                continue

            relative_path = file_path.relative_to(workspace_root).as_posix()

            if _is_excluded_name(filename, excluded_names):
                result.skipped += 1
                continue
            if _is_excluded_glob(relative_path, filename, excluded_globs):
                result.skipped += 1
                continue

            try:
                size = resolved.stat().st_size
            except OSError:
                result.skipped += 1
                continue

            result.total_bytes += size
            if result.total_bytes > settings.max_repository_size_bytes:
                raise RepositoryLimitExceededError(
                    "Repository exceeds the configured maximum size of "
                    f"{settings.max_repository_size_bytes} bytes"
                )

            result.total_candidates += 1
            if result.total_candidates > settings.max_files:
                raise RepositoryLimitExceededError(
                    "Repository exceeds the configured maximum of "
                    f"{settings.max_files} files"
                )

            extension = file_path.suffix.lower()
            if extension not in supported_extensions:
                result.skipped += 1
                continue

            if size > settings.max_file_size_bytes:
                result.skipped += 1
                continue

            data = _read_supported_content(resolved, settings.max_file_size_bytes)
            if data is None:
                result.skipped += 1
                continue

            language = detect_language(extension)
            content_hash = hashlib.sha256(data).hexdigest()

            result.files.append(
                DiscoveredFile(
                    file_path=relative_path,
                    extension=extension,
                    language=language,
                    size_bytes=len(data),
                    content_hash=content_hash,
                    processing_status="PENDING",
                )
            )

    return result
