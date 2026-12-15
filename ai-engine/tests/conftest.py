import shutil
from pathlib import Path

import pytest

from app.core.config import Settings

FIXTURE_REPO = Path(__file__).parent / "fixtures" / "sample_repo"


@pytest.fixture
def make_settings(tmp_path):
    def _make(**overrides) -> Settings:
        values = {
            "data_dir": str(tmp_path / "data"),
            "workspace_dir": str(tmp_path / "workspaces"),
            "internal_api_key": "test-internal-key",
            "github_token": None,
        }
        values.update(overrides)
        return Settings(**values)

    return _make


@pytest.fixture
def populated_repo(tmp_path) -> Path:
    root = tmp_path / "repo"
    shutil.copytree(FIXTURE_REPO, root)

    excluded_dirs = [
        "node_modules",
        "target",
        "dist",
        "build",
        "__pycache__",
        ".git",
        "venv",
        ".venv",
    ]
    for directory in excluded_dirs:
        target = root / directory / "nested"
        target.mkdir(parents=True, exist_ok=True)
        (target / "Excluded.java").write_text(
            "class Excluded {}\n", encoding="utf-8"
        )

    package_dir = root / "node_modules" / "package"
    package_dir.mkdir(parents=True, exist_ok=True)
    (package_dir / "index.js").write_text(
        "export const excluded = true;\n", encoding="utf-8"
    )
    root.joinpath("src", "app.min.js").write_text(
        "function minified(){}", encoding="utf-8"
    )
    root.joinpath("src", "schema.generated.ts").write_text(
        "export type Generated = string;\n", encoding="utf-8"
    )
    root.joinpath("src", "blob.py").write_bytes(b"binary\x00content")
    root.joinpath("yarn.lock").write_text("lock\n", encoding="utf-8")
    return root
