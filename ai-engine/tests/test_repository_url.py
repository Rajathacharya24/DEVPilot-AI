import pytest

from app.core.exceptions import InvalidRepositoryIdError, InvalidRepositoryUrlError
from app.utils.repository_url import (
    validate_github_repository_url,
    validate_repository_id,
)


@pytest.mark.parametrize(
    ("raw_url", "expected"),
    [
        ("https://github.com/octocat/Hello-World", "https://github.com/octocat/Hello-World.git"),
        ("https://github.com/octocat/Hello-World.git", "https://github.com/octocat/Hello-World.git"),
        ("https://github.com/acme-org/app.v2_1/", "https://github.com/acme-org/app.v2_1.git"),
        ("https://GITHUB.com/octocat/Hello-World", "https://github.com/octocat/Hello-World.git"),
    ],
)
def test_valid_github_repository_urls_are_normalized(raw_url, expected):
    assert validate_github_repository_url(raw_url) == expected


@pytest.mark.parametrize(
    "raw_url",
    [
        "",
        "not-a-url",
        "http://github.com/octocat/Hello-World",
        "git@github.com:octocat/Hello-World.git",
        "ssh://github.com/octocat/Hello-World.git",
        "file:///etc/passwd",
        "https://localhost/octocat/Hello-World",
        "https://127.0.0.1/octocat/Hello-World",
        "https://169.254.169.254/latest/meta-data",
        "https://github.com.evil.example/octocat/Hello-World",
        "https://user:pass@github.com/octocat/Hello-World",
        "https://github.com:8443/octocat/Hello-World",
        "https://github.com/octocat/Hello-World?token=abc",
        "https://github.com/octocat/Hello-World#main",
        "https://github.com/octocat",
        "https://github.com/octocat/Hello-World/extra",
        "https://github.com/../Hello-World",
        "https://github.com/octocat/..",
        "https://github.com/octocat/Hello World",
        "https://github.com/octocat/Hello-World\n",
    ],
)
def test_invalid_repository_urls_are_rejected(raw_url):
    with pytest.raises(InvalidRepositoryUrlError):
        validate_github_repository_url(raw_url)


def test_repository_id_validation_blocks_path_traversal():
    assert validate_repository_id("repo_123-abc") == "repo_123-abc"

    for bad_id in ["", "../etc", "a/b", "a.b", "..", "repo id", "repo\nid"]:
        with pytest.raises(InvalidRepositoryIdError):
            validate_repository_id(bad_id)
