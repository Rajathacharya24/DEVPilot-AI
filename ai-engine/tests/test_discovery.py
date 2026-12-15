import hashlib
from pathlib import Path

import pytest

from app.core.exceptions import RepositoryLimitExceededError
from app.services.discovery import detect_language, discover_repository_files


def test_detects_language_from_extension():
    assert detect_language(".java") == "java"
    assert detect_language(".PY") == "python"
    assert detect_language(".tsx") == "typescript"
    assert detect_language(".jsx") == "javascript"
    assert detect_language(".md") == "markdown"
    assert detect_language(".txt") == "unknown"


def test_discovers_supported_files_and_collects_metadata(populated_repo, make_settings):
    settings = make_settings()
    result = discover_repository_files(populated_repo, settings)

    paths = {file.file_path for file in result.files}
    assert paths == {
        "src/main/java/com/example/appointment/AppointmentService.java",
        "src/services/appointment_service.py",
        "src/web/service.ts",
        "src/web/component.tsx",
        "src/web/util.js",
        "config/application.yml",
        "README.md",
    }
    assert result.skipped > 0

    by_path = {file.file_path: file for file in result.files}
    java_file = by_path["src/main/java/com/example/appointment/AppointmentService.java"]
    raw = (populated_repo / java_file.file_path).read_bytes()
    assert java_file.extension == ".java"
    assert java_file.language == "java"
    assert java_file.size_bytes == len(raw)
    assert java_file.content_hash == hashlib.sha256(raw).hexdigest()
    assert java_file.processing_status == "PENDING"

    assert by_path["src/web/component.tsx"].language == "typescript"
    assert by_path["src/web/util.js"].language == "javascript"
    assert by_path["README.md"].language == "markdown"


def test_excludes_configured_directories_files_and_patterns(populated_repo, make_settings):
    result = discover_repository_files(populated_repo, make_settings())
    discovered = {file.file_path for file in result.files}

    for excluded_directory in [
        "node_modules",
        "target",
        "dist",
        "build",
        "__pycache__",
        ".git",
        "venv",
        ".venv",
    ]:
        assert not any(path.startswith(f"{excluded_directory}/") for path in discovered)

    assert "notes.txt" not in discovered
    assert "package-lock.json" not in discovered
    assert "yarn.lock" not in discovered
    assert "src/blob.py" not in discovered
    assert "src/app.min.js" not in discovered
    assert "src/schema.generated.ts" not in discovered


def test_supported_extensions_and_exclusions_are_configurable(populated_repo, make_settings):
    settings = make_settings(
        supported_extensions=".py",
        excluded_directories="services",
        excluded_file_names="",
        excluded_globs="",
    )
    result = discover_repository_files(populated_repo, settings)
    assert result.files == []


def test_rejects_oversized_repository_by_size(populated_repo, make_settings):
    settings = make_settings(max_repository_size_bytes=10)
    with pytest.raises(RepositoryLimitExceededError, match="maximum size"):
        discover_repository_files(populated_repo, settings)


def test_rejects_repository_with_too_many_files(populated_repo, make_settings):
    settings = make_settings(max_files=2)
    with pytest.raises(RepositoryLimitExceededError, match="maximum of 2 files"):
        discover_repository_files(populated_repo, settings)


def test_skips_symlinks_and_blocks_workspace_escape(tmp_path, make_settings):
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    outside = tmp_path / "outside.py"
    outside.write_text("secret = 1\n", encoding="utf-8")
    (workspace / "escape.py").symlink_to(outside)
    (workspace / "linked_dir").symlink_to(outside.parent, target_is_directory=True)
    (workspace / "safe.py").write_text("value = 1\n", encoding="utf-8")

    result = discover_repository_files(workspace, make_settings())
    assert [file.file_path for file in result.files] == ["safe.py"]
    assert result.skipped >= 2


def test_relative_paths_never_contain_traversal(populated_repo, make_settings):
    result = discover_repository_files(populated_repo, make_settings())
    for file in result.files:
        assert not Path(file.file_path).is_absolute()
        assert ".." not in Path(file.file_path).parts
